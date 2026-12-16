"""SQLite bağlantı yönetimi, işlem (transaction) kontrolü ve SQL sorgu geçmişi."""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import sqlite3
import time
from typing import Any, Callable, Iterator, Sequence


def _turkish_lower(text: str) -> str:
    """Türkçe büyük/küçük harf dönüşümü (İ->i, I->ı dahil)."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def _turkish_like(pattern: Any, value: Any) -> bool:
    """SQLite LIKE operatörü için Türkçe harf duyarlı eşleştirme."""
    if pattern is None or value is None:
        return False
    pat = _turkish_lower(str(pattern))
    val = _turkish_lower(str(value))

    # SQL LIKE joker karakterlerini (% ve _) güvenli düzenli ifadeye dönüştür
    regex_parts = ["^"]
    for ch in pat:
        if ch == "%":
            regex_parts.append(".*")
        elif ch == "_":
            regex_parts.append(".")
        else:
            regex_parts.append(re.escape(ch))
    regex_parts.append("$")
    return re.match("".join(regex_parts), val, flags=re.DOTALL) is not None


class DatabaseError(Exception):
    """Veritabanı kısıtlaması veya SQL yürütme hatasını kullanıcı dostu biçimde taşır."""


@dataclass(frozen=True)
class QueryLogEntry:
    """Çalıştırılan her SQL sorgusunun denetim kaydı."""

    timestamp: str
    sql: str
    params: tuple[Any, ...]
    duration_ms: float
    row_count: int


def translate_sqlite_error(exc: sqlite3.Error) -> str:
    """SQLite hata mesajlarını anlaşılır Türkçe kurumsal hata mesajlarına dönüştürür."""
    raw = str(exc).strip()
    # Veritabanı trigger'larından gelen özel Türkçe hata mesajlarını aynen koru
    if raw.startswith("HATA:"):
        return raw

    lower = raw.lower()
    if "unique constraint failed" in lower:
        detail = raw.split(":", 1)[-1].strip() if ":" in raw else raw
        return f"Kayıt zaten mevcut (tekil alan çakışması): {detail}"
    if "foreign key constraint failed" in lower:
        return (
            "İlişkili kayıt bulunduğu için bu işlem gerçekleştirilemedi. "
            "Önce bağlı alt kayıtları kontrol ediniz."
        )
    if "check constraint failed" in lower:
        detail = raw.split(":", 1)[-1].strip() if ":" in raw else raw
        return f"Alan doğrulama kuralı sağlanmadı: {detail}"
    if "not null constraint failed" in lower:
        detail = raw.split(":", 1)[-1].strip() if ":" in raw else raw
        return f"Zorunlu alan boş bırakılamaz: {detail}"
    return f"Veritabanı hatası: {raw}"


class DatabaseManager:
    """SQLite veritabanı bağlantılarını ve parametreli SQL yürütmesini yönetir."""

    def __init__(
        self,
        db_path: str | Path,
        schema_path: str | Path | None = None,
        max_history: int = 100,
    ) -> None:
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path) if schema_path else None
        self._query_history: deque[QueryLogEntry] = deque(maxlen=max_history)
        self._on_query_callbacks: list[Callable[[QueryLogEntry], None]] = []

        self._ensure_database()

    def _ensure_database(self) -> None:
        """Veritabanı dosyası yoksa şema dosyasından yeni veritabanı oluşturur."""
        if self.db_path.exists():
            return
        if self.schema_path and self.schema_path.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            schema_sql = self.schema_path.read_text(encoding="utf-8")
            conn = sqlite3.connect(self.db_path)
            try:
                conn.execute("PRAGMA foreign_keys = ON;")
                conn.executescript(schema_sql)
                conn.commit()
            finally:
                conn.close()
        else:
            raise DatabaseError(f"Veritabanı dosyası bulunamadı: {self.db_path}")

    def switch_database(self, new_db_path: str | Path) -> None:
        """Çalışma zamanında farklı bir SQLite veritabanı dosyasına geçiş yapar."""
        target = Path(new_db_path)
        if not target.exists():
            raise DatabaseError(f"Seçilen veritabanı dosyası bulunamadı: {target}")

        # Hedef dosyanın geçerli havayolu şemasına sahip olduğunu doğrula
        conn = sqlite3.connect(target)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            required = {"HAVALIMANI", "SEFER", "YOLCU", "BILET", "UCAK"}
            missing = sorted(required - tables)
            if missing:
                raise DatabaseError(
                    "Seçilen dosya geçerli bir havayolu veritabanı değil. "
                    f"Eksik tablolar: {', '.join(missing)}"
                )
        except sqlite3.Error as exc:
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        finally:
            conn.close()

        self.db_path = target

    def add_query_listener(self, callback: Callable[[QueryLogEntry], None]) -> None:
        """Her SQL yürütmesinden sonra bildirim alacak dinleyici ekler."""
        self._on_query_callbacks.append(callback)

    @property
    def query_history(self) -> list[QueryLogEntry]:
        """En yeniden en eskiye doğru son çalıştırılan SQL sorgularını döndürür."""
        return list(reversed(self._query_history))

    def _record_query(
        self,
        sql: str,
        params: Sequence[Any],
        duration_ms: float,
        row_count: int,
    ) -> None:
        compact_sql = " ".join(sql.strip().split())
        entry = QueryLogEntry(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            sql=compact_sql,
            params=tuple(params),
            duration_ms=round(duration_ms, 2),
            row_count=row_count,
        )
        self._query_history.append(entry)
        for callback in self._on_query_callbacks:
            try:
                callback(entry)
            except Exception:
                # Arayüz dinleyicisi hatası veritabanı işlemini kesintiye uğratmamalı
                pass

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.create_function("like", 2, _turkish_like)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Birden fazla SQL ifadesini atomik bir işlem içinde çalıştırır."""
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        """Parametreli SELECT sorgusu çalıştırır ve tüm satırları sözlük listesi olarak döndürür."""
        start = time.perf_counter()
        conn = self._connect()
        try:
            cursor = conn.execute(sql, params)
            rows = [dict(row) for row in cursor.fetchall()]
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self._record_query(sql, params, elapsed_ms, len(rows))
            return rows
        except sqlite3.Error as exc:
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        finally:
            conn.close()

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        """Parametreli SELECT sorgusu çalıştırır ve ilk satırı sözlük veya None olarak döndürür."""
        start = time.perf_counter()
        conn = self._connect()
        try:
            cursor = conn.execute(sql, params)
            row = cursor.fetchone()
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self._record_query(sql, params, elapsed_ms, 1 if row is not None else 0)
            return dict(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        finally:
            conn.close()

    def execute_write(
        self,
        sql: str,
        params: Sequence[Any] = (),
        conn: sqlite3.Connection | None = None,
    ) -> tuple[int, int]:
        """
        INSERT, UPDATE veya DELETE sorgusunu çalıştırır.

        Dönüş değeri: (lastrowid, rowcount)
        """
        start = time.perf_counter()
        owns_connection = conn is None
        active_conn = self._connect() if owns_connection else conn
        assert active_conn is not None
        try:
            cursor = active_conn.execute(sql, params)
            if owns_connection:
                active_conn.commit()
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self._record_query(sql, params, elapsed_ms, cursor.rowcount)
            return int(cursor.lastrowid or 0), int(cursor.rowcount)
        except sqlite3.Error as exc:
            if owns_connection:
                active_conn.rollback()
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        finally:
            if owns_connection:
                active_conn.close()

    def execute_custom_sql(
        self,
        sql: str,
        allow_write: bool = False,
    ) -> tuple[list[str], list[tuple[Any, ...]], int, float]:
        """
        SQL Konsolu ekranından girilen kullanıcı sorgusunu çalıştırır.

        Varsayılan olarak yalnızca salt-okunur (SELECT / WITH / PRAGMA / EXPLAIN)
        sorgulara izin verir; allow_write=True ise yazma sorgularını da çalıştırır.
        """
        cleaned = sql.strip()
        if not cleaned:
            raise DatabaseError("Çalıştırılacak SQL sorgusu boş olamaz.")

        # Yorum satırlarını atlayarak ilk SQL anahtar kelimesini belirle
        first_keyword = ""
        for line in cleaned.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("--"):
                continue
            first_keyword = stripped.split()[0].upper()
            break

        read_only_keywords = {"SELECT", "WITH", "PRAGMA", "EXPLAIN"}
        if not allow_write and first_keyword not in read_only_keywords:
            raise DatabaseError(
                "Güvenlik gereği yalnızca okuma sorguları (SELECT / WITH / PRAGMA) etkindir. "
                "Değişiklik sorgusu çalıştırmak için 'Yazma sorgularına izin ver' seçeneğini işaretleyiniz."
            )

        start = time.perf_counter()
        conn = self._connect()
        try:
            cursor = conn.execute(cleaned)
            if cursor.description is not None:
                columns = [col[0] for col in cursor.description]
                rows = [tuple(row) for row in cursor.fetchall()]
                row_count = len(rows)
            else:
                columns = []
                rows = []
                row_count = cursor.rowcount
            if allow_write:
                conn.commit()
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            self._record_query(cleaned, (), elapsed_ms, row_count)
            return columns, rows, row_count, elapsed_ms
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(translate_sqlite_error(exc)) from exc
        finally:
            conn.close()
