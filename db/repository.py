"""
Havayolu operasyon veritabanı için tüm SQL sorgularını barındıran depo (repository) katmanı.

Bu modüldeki her arama, filtreleme, ekleme, güncelleme, silme ve raporlama işlemi
doğrudan açık ve parametreli SQL sorguları ile gerçekleştirilir.
"""

from __future__ import annotations

from typing import Any

from db.connection import DatabaseError, DatabaseManager

# Şemadaki CHECK kısıtlarıyla birebir uyumlu sabit durum listeleri
UCAK_DURUMLARI = ("AKTIF", "BAKIMDA", "HIZMET_DISI")
KABIN_SINIFLARI = ("EKONOMI", "BUSINESS", "FIRST")
SEFER_DURUMLARI = (
    "PLANLANDI",
    "CHECK_IN",
    "BOARDING",
    "HAVADA",
    "TAMAMLANDI",
    "ROTARLI",
    "IPTAL",
)
BILET_DURUMLARI = ("REZERVE", "KESILDI", "CHECK_IN", "UCUSTA", "IPTAL", "IADE")
PARA_BIRIMLERI = ("TRY", "USD", "EUR", "GBP")

# SQL Konsolu için hazır kurumsal rapor sorguları (ilk 5 sorgu: 3+ tablo JOIN, Aggregate, GROUP BY ve HAVING)
HAZIR_SQL_RAPORLARI: dict[str, str] = {
    "Rapor 1: Güzergah Bazlı Gelir ve Fiyat Analizi (JOIN + GROUP BY + HAVING)": """
SELECT
    hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
    COUNT(DISTINCT s.sefer_id) AS sefer_sayisi,
    COUNT(b.bilet_id) AS aktif_bilet_sayisi,
    ROUND(SUM(b.tutar), 2) AS toplam_bilet_geliri,
    ROUND(AVG(b.tutar), 2) AS ortalama_bilet_tutari,
    MIN(b.tutar) AS en_dusuk_tutar,
    MAX(b.tutar) AS en_yuksek_tutar
FROM BILET b
JOIN SEFER s ON s.sefer_id = b.sefer_id
JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
JOIN ROTA r ON r.rota_id = tu.rota_id
JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
WHERE b.durum NOT IN ('IPTAL', 'IADE')
GROUP BY hk.iata_kodu, hv.iata_kodu
HAVING SUM(b.tutar) >= 5000
ORDER BY toplam_bilet_geliri DESC;
""".strip(),
    "Rapor 2: Bagaj Hakkını Aşan Yolcular ve Aşım Ücreti (JOIN + GROUP BY + HAVING)": """
SELECT
    rz.pnr_kodu,
    y.ad || ' ' || y.soyad AS yolcu_adi,
    tu.ucus_no,
    COUNT(bg.bagaj_id) AS bagaj_adedi,
    ROUND(SUM(bg.agirlik_kg), 2) AS toplam_bagaj_kg,
    b.bagaj_hakki_kg,
    ROUND(SUM(bg.agirlik_kg) - b.bagaj_hakki_kg, 2) AS asim_kg,
    ROUND((SUM(bg.agirlik_kg) - b.bagaj_hakki_kg) * b.fazla_kg_ucreti, 2) AS asim_ucreti
FROM BAGAJ bg
JOIN BILET b ON b.bilet_id = bg.bilet_id
JOIN REZERVASYON rz ON rz.rezervasyon_id = b.rezervasyon_id
JOIN YOLCU y ON y.yolcu_id = b.yolcu_id
JOIN SEFER s ON s.sefer_id = b.sefer_id
JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
GROUP BY b.bilet_id, rz.pnr_kodu, y.ad, y.soyad, tu.ucus_no, b.bagaj_hakki_kg, b.fazla_kg_ucreti
HAVING SUM(bg.agirlik_kg) > b.bagaj_hakki_kg
ORDER BY asim_ucreti DESC;
""".strip(),
    "Rapor 3: Uçak ve Model Bazlı Sefer ve Gelir Performansı (JOIN + GROUP BY + HAVING)": """
SELECT
    u.kuyruk_kodu,
    ut.uretici || ' ' || ut.model AS ucak_modeli,
    COUNT(DISTINCT s.sefer_id) AS sefer_sayisi,
    COUNT(b.bilet_id) AS toplam_bilet,
    ROUND(SUM(b.tutar), 2) AS toplam_bilet_geliri,
    ROUND(AVG(b.tutar), 2) AS ort_bilet_tutari
FROM UCAK u
JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = u.ucak_tipi_id
JOIN SEFER s ON s.ucak_id = u.ucak_id
JOIN BILET b ON b.sefer_id = s.sefer_id
WHERE u.durum = 'AKTIF' AND b.durum NOT IN ('IPTAL', 'IADE')
GROUP BY u.ucak_id, u.kuyruk_kodu, ut.uretici, ut.model
HAVING COUNT(b.bilet_id) >= 1
ORDER BY toplam_bilet_geliri DESC;
""".strip(),
    "Rapor 4: Kabin Sınıfı Bazlı Check-in Yolcu ve Gelir Dağılımı (JOIN + GROUP BY + HAVING)": """
SELECT
    k.kabin_sinifi,
    COUNT(ci.bilet_id) AS checkin_yolcu_sayisi,
    ROUND(SUM(b.tutar), 2) AS toplam_gelir,
    ROUND(AVG(b.tutar), 2) AS ortalama_tutar,
    MAX(b.tutar) AS en_yuksek_bilet
FROM CHECK_IN ci
JOIN BILET b ON b.bilet_id = ci.bilet_id
JOIN KOLTUK_ATAMA ka ON ka.bilet_id = b.bilet_id
JOIN KOLTUK k ON k.koltuk_id = ka.koltuk_id
GROUP BY k.kabin_sinifi
HAVING COUNT(ci.bilet_id) >= 1
ORDER BY toplam_gelir DESC;
""".strip(),
    "Rapor 5: Rezervasyon (PNR) Bazlı Yolcu, Tutar ve Bagaj Özeti (JOIN + GROUP BY + HAVING)": """
SELECT
    rz.pnr_kodu,
    COUNT(DISTINCT y.yolcu_id) AS yolcu_sayisi,
    COUNT(b.bilet_id) AS bilet_sayisi,
    ROUND(SUM(b.tutar), 2) AS toplam_bilet_tutari,
    ROUND(AVG(b.tutar), 2) AS ortalama_bilet_tutari,
    ROUND(COALESCE(SUM(bg.bilet_bagaj_kg), 0), 2) AS toplam_bagaj_kg
FROM REZERVASYON rz
JOIN BILET b ON b.rezervasyon_id = rz.rezervasyon_id
JOIN YOLCU y ON y.yolcu_id = b.yolcu_id
LEFT JOIN (
    SELECT bilet_id, SUM(agirlik_kg) AS bilet_bagaj_kg
    FROM BAGAJ
    GROUP BY bilet_id
) bg ON bg.bilet_id = b.bilet_id
WHERE b.durum NOT IN ('IPTAL', 'IADE')
GROUP BY rz.rezervasyon_id, rz.pnr_kodu
HAVING SUM(b.tutar) >= 6000
ORDER BY toplam_bilet_tutari DESC;
""".strip(),
    "Sefer Doluluk ve Gelir Raporu (VIEW)": """
SELECT
    sefer_id,
    ucus_no,
    guzergah,
    planli_kalkis,
    sefer_durumu,
    kuyruk_kodu,
    toplam_kapasite,
    satilan_bilet_sayisi,
    bos_koltuk_sayisi,
    doluluk_orani_yuzde,
    bilet_geliri,
    bagaj_asim_geliri,
    toplam_gelir
FROM vw_sefer_doluluk_ve_gelir
ORDER BY planli_kalkis DESC;
""".strip(),
    "Bagaj Aşımı Olan Yolcular": """
SELECT
    o.pnr_kodu,
    o.bilet_no,
    o.yolcu_adi,
    o.ucus_no,
    o.guzergah,
    b.bagaj_hakki_kg,
    o.toplam_bagaj_kg,
    o.asim_kg,
    o.bagaj_asim_ucreti,
    o.para_birimi
FROM vw_yolcu_bilet_ozet o
JOIN BILET b ON b.bilet_id = o.bilet_id
WHERE o.asim_kg > 0
ORDER BY o.bagaj_asim_ucreti DESC;
""".strip(),
    "Aktif Seferlerdeki Müsait Koltuklar": """
SELECT
    sefer_id,
    ucus_no,
    planli_kalkis,
    kabin_sinifi,
    COUNT(*) AS musait_koltuk_adedi,
    GROUP_CONCAT(koltuk_no, ', ') AS koltuklar
FROM vw_musait_koltuklar
GROUP BY sefer_id, ucus_no, planli_kalkis, kabin_sinifi
ORDER BY planli_kalkis, ucus_no, kabin_sinifi;
""".strip(),
    "Güzergah Bazlı Gelir ve Bilet Özeti": """
SELECT
    guzergah,
    COUNT(sefer_id) AS sefer_sayisi,
    SUM(satilan_bilet_sayisi) AS toplam_satilan_bilet,
    ROUND(AVG(doluluk_orani_yuzde), 2) AS ortalama_doluluk_yuzde,
    ROUND(SUM(bilet_geliri), 2) AS toplam_bilet_geliri,
    ROUND(SUM(bagaj_asim_geliri), 2) AS toplam_bagaj_geliri,
    ROUND(SUM(toplam_gelir), 2) AS genel_toplam_gelir
FROM vw_sefer_doluluk_ve_gelir
GROUP BY guzergah
ORDER BY genel_toplam_gelir DESC;
""".strip(),
    "Yolcu Bazlı Toplam Harcama ve Uçuş Sayısı": """
SELECT
    y.yolcu_id,
    y.ad || ' ' || y.soyad AS yolcu_adi,
    y.e_posta,
    COUNT(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN 1 END) AS aktif_bilet_sayisi,
    ROUND(COALESCE(SUM(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN b.tutar ELSE 0 END), 0), 2) AS toplam_bilet_tutari,
    ROUND(COALESCE(SUM(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN vbh.bagaj_asim_ucreti ELSE 0 END), 0), 2) AS toplam_bagaj_asimi
FROM YOLCU y
LEFT JOIN BILET b ON b.yolcu_id = y.yolcu_id
LEFT JOIN vw_bilet_bagaj_hesap vbh ON vbh.bilet_id = b.bilet_id
GROUP BY y.yolcu_id
ORDER BY toplam_bilet_tutari DESC, y.soyad ASC;
""".strip(),
    "Filo Kullanım ve Sefer Dağılımı": """
SELECT
    u.kuyruk_kodu,
    ut.tip_kodu,
    ut.uretici || ' ' || ut.model AS ucak_modeli,
    u.durum AS ucak_durumu,
    (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id) AS koltuk_kapasitesi,
    COUNT(s.sefer_id) AS toplam_sefer_sayisi,
    COUNT(CASE WHEN s.durum != 'IPTAL' THEN 1 END) AS aktif_sefer_sayisi
FROM UCAK u
JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = u.ucak_tipi_id
LEFT JOIN SEFER s ON s.ucak_id = u.ucak_id
GROUP BY u.ucak_id
ORDER BY toplam_sefer_sayisi DESC, u.kuyruk_kodu ASC;
""".strip(),
}


class AirlineRepository:
    """Tüm havayolu tabloları için parametreli SQL CRUD, arama, filtreleme ve raporlama metotları."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # =========================================================================
    # 1. GENEL BAKIŞ (DASHBOARD) VE ÖZET RAPORLAR
    # =========================================================================

    def get_dashboard_summary(self) -> dict[str, Any]:
        """Ana ekran KPI kartları için tek seferde özet metrikleri SQL ile hesaplar."""
        sql = """
        SELECT
            (SELECT COUNT(*) FROM SEFER) AS toplam_sefer,
            (SELECT COUNT(*) FROM SEFER WHERE durum IN ('PLANLANDI', 'CHECK_IN', 'BOARDING', 'HAVADA', 'ROTARLI')) AS aktif_sefer,
            (SELECT COUNT(*) FROM BILET WHERE durum NOT IN ('IPTAL', 'IADE')) AS aktif_bilet,
            (SELECT COUNT(*) FROM CHECK_IN) AS checkin_sayisi,
            (SELECT COUNT(*) FROM YOLCU) AS toplam_yolcu,
            (SELECT COUNT(*) FROM UCAK WHERE durum = 'AKTIF') AS aktif_ucak,
            (SELECT COUNT(*) FROM UCAK) AS toplam_ucak,
            (SELECT ROUND(COALESCE(AVG(doluluk_orani_yuzde), 0.0), 2)
               FROM vw_sefer_doluluk_ve_gelir
              WHERE sefer_durumu != 'IPTAL') AS ortalama_doluluk,
            (SELECT ROUND(COALESCE(SUM(toplam_gelir), 0.0), 2)
               FROM vw_sefer_doluluk_ve_gelir) AS toplam_gelir,
            (SELECT ROUND(COALESCE(SUM(agirlik_kg), 0.0), 2)
               FROM BAGAJ) AS toplam_bagaj_kg
        """
        row = self.db.fetch_one(sql)
        return row or {}

    def list_sefer_doluluk_ve_gelir(
        self,
        durum: str | None = None,
        search: str = "",
        guzergah: str | None = None,
        kuyruk_kodu: str | None = None,
    ) -> list[dict[str, Any]]:
        """vw_sefer_doluluk_ve_gelir görünümünü tablo sütunlarıyla uyumlu filtrelerle sorgular."""
        conditions: list[str] = []
        params: list[Any] = []

        if durum and durum != "Tümü":
            conditions.append("sefer_durumu = ?")
            params.append(durum)

        if guzergah and guzergah != "Tümü":
            conditions.append("guzergah = ?")
            params.append(guzergah)

        if kuyruk_kodu and kuyruk_kodu != "Tümü":
            conditions.append("kuyruk_kodu = ?")
            params.append(kuyruk_kodu)

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(ucus_no LIKE ? OR guzergah LIKE ? OR kuyruk_kodu LIKE ? OR ucak_tipi LIKE ?)"
            )
            params.extend([like_val, like_val, like_val, like_val])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            sefer_id,
            ucus_no,
            guzergah,
            planli_kalkis,
            planli_varis,
            sefer_durumu,
            kuyruk_kodu,
            ucak_tipi,
            toplam_kapasite,
            satilan_bilet_sayisi,
            checkin_yolcu_sayisi,
            bos_koltuk_sayisi,
            doluluk_orani_yuzde,
            bilet_geliri,
            bagaj_asim_geliri,
            toplam_gelir
        FROM vw_sefer_doluluk_ve_gelir
        {where_clause}
        ORDER BY planli_kalkis DESC, sefer_id DESC
        """
        return self.db.fetch_all(sql, params)

    def get_guzergah_gelir_raporu(self) -> list[dict[str, Any]]:
        """Güzergah bazlı toplam sefer, bilet, doluluk ve gelir özetini döndürür."""
        sql = """
        SELECT
            guzergah,
            COUNT(sefer_id) AS sefer_sayisi,
            SUM(satilan_bilet_sayisi) AS satilan_bilet,
            ROUND(AVG(doluluk_orani_yuzde), 2) AS ort_doluluk,
            ROUND(SUM(toplam_gelir), 2) AS toplam_gelir
        FROM vw_sefer_doluluk_ve_gelir
        GROUP BY guzergah
        ORDER BY toplam_gelir DESC, guzergah ASC
        """
        return self.db.fetch_all(sql)

    # =========================================================================
    # 2. HAVALİMANI (HAVALIMANI)
    # =========================================================================

    def list_havalimanlari(
        self,
        search: str = "",
        ulke_kodu: str | None = None,
        saat_dilimi: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append("(iata_kodu LIKE ? OR ad LIKE ? OR sehir LIKE ? OR saat_dilimi LIKE ?)")
            params.extend([like_val, like_val, like_val, like_val])

        if ulke_kodu and ulke_kodu != "Tümü":
            conditions.append("ulke_kodu = ?")
            params.append(ulke_kodu.upper())

        if saat_dilimi and saat_dilimi != "Tümü":
            conditions.append("saat_dilimi = ?")
            params.append(saat_dilimi)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            havalimani_id,
            iata_kodu,
            ad,
            sehir,
            ulke_kodu,
            saat_dilimi
        FROM HAVALIMANI
        {where_clause}
        ORDER BY iata_kodu ASC
        """
        return self.db.fetch_all(sql, params)

    def list_ulkeler(self) -> list[str]:
        rows = self.db.fetch_all(
            "SELECT DISTINCT ulke_kodu FROM HAVALIMANI ORDER BY ulke_kodu ASC"
        )
        return [r["ulke_kodu"] for r in rows]

    def list_saat_dilimleri(self) -> list[str]:
        rows = self.db.fetch_all(
            "SELECT DISTINCT saat_dilimi FROM HAVALIMANI ORDER BY saat_dilimi ASC"
        )
        return [r["saat_dilimi"] for r in rows]

    def add_havalimani(
        self,
        iata_kodu: str,
        ad: str,
        sehir: str,
        ulke_kodu: str,
        saat_dilimi: str,
    ) -> int:
        sql = """
        INSERT INTO HAVALIMANI (iata_kodu, ad, sehir, ulke_kodu, saat_dilimi)
        VALUES (?, ?, ?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (
                iata_kodu.strip().upper(),
                ad.strip(),
                sehir.strip(),
                ulke_kodu.strip().upper(),
                saat_dilimi.strip(),
            ),
        )
        return last_id

    def update_havalimani(
        self,
        havalimani_id: int,
        iata_kodu: str,
        ad: str,
        sehir: str,
        ulke_kodu: str,
        saat_dilimi: str,
    ) -> int:
        sql = """
        UPDATE HAVALIMANI
        SET iata_kodu = ?,
            ad = ?,
            sehir = ?,
            ulke_kodu = ?,
            saat_dilimi = ?
        WHERE havalimani_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (
                iata_kodu.strip().upper(),
                ad.strip(),
                sehir.strip(),
                ulke_kodu.strip().upper(),
                saat_dilimi.strip(),
                havalimani_id,
            ),
        )
        return rowcount

    def delete_havalimani(self, havalimani_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM HAVALIMANI WHERE havalimani_id = ?",
            (havalimani_id,),
        )
        return rowcount

    # =========================================================================
    # 3. ROTA VE TARİFELİ UÇUŞ (ROTA, TARIFELI_UCUS)
    # =========================================================================

    def list_rotalar(
        self,
        search: str = "",
        kalkis_iata: str | None = None,
        varis_iata: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(hk.iata_kodu LIKE ? OR hk.sehir LIKE ? OR hv.iata_kodu LIKE ? "
                "OR hv.sehir LIKE ? OR (hk.iata_kodu || ' -> ' || hv.iata_kodu) LIKE ?)"
            )
            params.extend([like_val, like_val, like_val, like_val, like_val])

        if kalkis_iata and kalkis_iata != "Tümü":
            conditions.append("hk.iata_kodu = ?")
            params.append(kalkis_iata)

        if varis_iata and varis_iata != "Tümü":
            conditions.append("hv.iata_kodu = ?")
            params.append(varis_iata)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            r.rota_id,
            r.kalkis_havalimani_id,
            hk.iata_kodu AS kalkis_iata,
            hk.sehir AS kalkis_sehir,
            r.varis_havalimani_id,
            hv.iata_kodu AS varis_iata,
            hv.sehir AS varis_sehir,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah
        FROM ROTA r
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        {where_clause}
        ORDER BY hk.iata_kodu ASC, hv.iata_kodu ASC
        """
        return self.db.fetch_all(sql, params)

    def list_guzergahlar(self) -> list[str]:
        rows = self.db.fetch_all(
            """
            SELECT DISTINCT hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah
            FROM ROTA r
            JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
            JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
            ORDER BY guzergah ASC
            """
        )
        return [r["guzergah"] for r in rows]

    def add_rota(self, kalkis_havalimani_id: int, varis_havalimani_id: int) -> int:
        sql = """
        INSERT INTO ROTA (kalkis_havalimani_id, varis_havalimani_id)
        VALUES (?, ?)
        """
        last_id, _ = self.db.execute_write(sql, (kalkis_havalimani_id, varis_havalimani_id))
        return last_id

    def delete_rota(self, rota_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM ROTA WHERE rota_id = ?",
            (rota_id,),
        )
        return rowcount

    def list_tarifeli_ucuslar(
        self,
        search: str = "",
        kalkis_iata: str | None = None,
        varis_iata: str | None = None,
        guzergah: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(tu.ucus_no LIKE ? OR hk.iata_kodu LIKE ? OR hv.iata_kodu LIKE ? "
                "OR hk.sehir LIKE ? OR hv.sehir LIKE ? OR (hk.iata_kodu || ' -> ' || hv.iata_kodu) LIKE ?)"
            )
            params.extend([like_val] * 6)

        if kalkis_iata and kalkis_iata != "Tümü":
            conditions.append("hk.iata_kodu = ?")
            params.append(kalkis_iata)

        if varis_iata and varis_iata != "Tümü":
            conditions.append("hv.iata_kodu = ?")
            params.append(varis_iata)

        if guzergah and guzergah != "Tümü":
            conditions.append("(hk.iata_kodu || ' -> ' || hv.iata_kodu) = ?")
            params.append(guzergah)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            tu.tarifeli_ucus_id,
            tu.ucus_no,
            tu.rota_id,
            hk.iata_kodu AS kalkis_iata,
            hv.iata_kodu AS varis_iata,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            hk.sehir || ' - ' || hv.sehir AS sehir_parkuru
        FROM TARIFELI_UCUS tu
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        {where_clause}
        ORDER BY tu.ucus_no ASC
        """
        return self.db.fetch_all(sql, params)

    def add_tarifeli_ucus(self, rota_id: int, ucus_no: str) -> int:
        sql = """
        INSERT INTO TARIFELI_UCUS (rota_id, ucus_no)
        VALUES (?, ?)
        """
        last_id, _ = self.db.execute_write(sql, (rota_id, ucus_no.strip().upper()))
        return last_id

    def update_tarifeli_ucus(self, tarifeli_ucus_id: int, rota_id: int, ucus_no: str) -> int:
        sql = """
        UPDATE TARIFELI_UCUS
        SET rota_id = ?, ucus_no = ?
        WHERE tarifeli_ucus_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (rota_id, ucus_no.strip().upper(), tarifeli_ucus_id),
        )
        return rowcount

    def delete_tarifeli_ucus(self, tarifeli_ucus_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM TARIFELI_UCUS WHERE tarifeli_ucus_id = ?",
            (tarifeli_ucus_id,),
        )
        return rowcount

    # =========================================================================
    # 4. UÇAK TİPİ, KOLTUK VE FİLO (UCAK_TIPI, KOLTUK, UCAK)
    # =========================================================================

    def list_ucak_tipleri(
        self,
        search: str = "",
        uretici: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append("(ut.tip_kodu LIKE ? OR ut.uretici LIKE ? OR ut.model LIKE ?)")
            params.extend([like_val, like_val, like_val])

        if uretici and uretici != "Tümü":
            conditions.append("ut.uretici = ?")
            params.append(uretici)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            ut.ucak_tipi_id,
            ut.tip_kodu,
            ut.uretici,
            ut.model,
            (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = ut.ucak_tipi_id) AS koltuk_sayisi,
            (SELECT COUNT(*) FROM UCAK u WHERE u.ucak_tipi_id = ut.ucak_tipi_id) AS ucak_sayisi
        FROM UCAK_TIPI ut
        {where_clause}
        ORDER BY ut.tip_kodu ASC
        """
        return self.db.fetch_all(sql, params)

    def list_ureticiler(self) -> list[str]:
        rows = self.db.fetch_all(
            "SELECT DISTINCT uretici FROM UCAK_TIPI ORDER BY uretici ASC"
        )
        return [r["uretici"] for r in rows]

    def add_ucak_tipi(self, tip_kodu: str, uretici: str, model: str) -> int:
        sql = """
        INSERT INTO UCAK_TIPI (tip_kodu, uretici, model)
        VALUES (?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (tip_kodu.strip().upper(), uretici.strip(), model.strip()),
        )
        return last_id

    def update_ucak_tipi(
        self,
        ucak_tipi_id: int,
        tip_kodu: str,
        uretici: str,
        model: str,
    ) -> int:
        sql = """
        UPDATE UCAK_TIPI
        SET tip_kodu = ?, uretici = ?, model = ?
        WHERE ucak_tipi_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (tip_kodu.strip().upper(), uretici.strip(), model.strip(), ucak_tipi_id),
        )
        return rowcount

    def delete_ucak_tipi(self, ucak_tipi_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM UCAK_TIPI WHERE ucak_tipi_id = ?",
            (ucak_tipi_id,),
        )
        return rowcount

    def list_koltuklar(
        self,
        ucak_tipi_id: int | None = None,
        kabin_sinifi: str | None = None,
        search: str = "",
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if ucak_tipi_id is not None:
            conditions.append("k.ucak_tipi_id = ?")
            params.append(ucak_tipi_id)

        if kabin_sinifi and kabin_sinifi != "Tümü":
            conditions.append("k.kabin_sinifi = ?")
            params.append(kabin_sinifi)

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append("(k.koltuk_no LIKE ? OR ut.tip_kodu LIKE ?)")
            params.extend([like_val, like_val])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            k.koltuk_id,
            k.ucak_tipi_id,
            ut.tip_kodu,
            k.koltuk_no,
            k.kabin_sinifi
        FROM KOLTUK k
        JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = k.ucak_tipi_id
        {where_clause}
        ORDER BY ut.tip_kodu ASC, CAST(k.koltuk_no AS INTEGER) ASC, k.koltuk_no ASC
        """
        return self.db.fetch_all(sql, params)

    def add_koltuk(self, ucak_tipi_id: int, koltuk_no: str, kabin_sinifi: str) -> int:
        sql = """
        INSERT INTO KOLTUK (ucak_tipi_id, koltuk_no, kabin_sinifi)
        VALUES (?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (ucak_tipi_id, koltuk_no.strip().upper(), kabin_sinifi.strip().upper()),
        )
        return last_id

    def add_koltuk_toplu(
        self,
        ucak_tipi_id: int,
        baslangic_sira: int,
        bitis_sira: int,
        harfler: str,
        kabin_sinifi: str,
    ) -> int:
        """Belirtilen sıra aralığı ve harfler için toplu koltuk ekler (mevcut olanları atlar)."""
        temiz_harfler = [ch.upper() for ch in harfler.strip() if ch.isalpha()]
        if baslangic_sira <= 0 or bitis_sira < baslangic_sira or not temiz_harfler:
            raise DatabaseError("Geçerli bir sıra aralığı ve en az bir koltuk harfi giriniz.")

        eklenen = 0
        sql = """
        INSERT OR IGNORE INTO KOLTUK (ucak_tipi_id, koltuk_no, kabin_sinifi)
        VALUES (?, ?, ?)
        """
        with self.db.transaction() as conn:
            for sira in range(baslangic_sira, bitis_sira + 1):
                for harf in temiz_harfler:
                    koltuk_no = f"{sira}{harf}"
                    _, rowcount = self.db.execute_write(
                        sql,
                        (ucak_tipi_id, koltuk_no, kabin_sinifi.strip().upper()),
                        conn=conn,
                    )
                    eklenen += rowcount
        return eklenen

    def delete_koltuk(self, koltuk_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM KOLTUK WHERE koltuk_id = ?",
            (koltuk_id,),
        )
        return rowcount

    def list_ucaklar(
        self,
        search: str = "",
        durum: str | None = None,
        ucak_tipi_id: int | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(u.kuyruk_kodu LIKE ? OR ut.tip_kodu LIKE ? OR ut.uretici LIKE ? OR ut.model LIKE ?)"
            )
            params.extend([like_val, like_val, like_val, like_val])

        if durum and durum != "Tümü":
            conditions.append("u.durum = ?")
            params.append(durum)

        if ucak_tipi_id is not None:
            conditions.append("u.ucak_tipi_id = ?")
            params.append(ucak_tipi_id)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            u.ucak_id,
            u.ucak_tipi_id,
            u.kuyruk_kodu,
            ut.tip_kodu,
            ut.uretici || ' ' || ut.model AS ucak_modeli,
            u.durum,
            (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id) AS koltuk_kapasitesi,
            (SELECT COUNT(*) FROM SEFER s WHERE s.ucak_id = u.ucak_id AND s.durum != 'IPTAL') AS aktif_sefer_sayisi
        FROM UCAK u
        JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = u.ucak_tipi_id
        {where_clause}
        ORDER BY u.kuyruk_kodu ASC
        """
        return self.db.fetch_all(sql, params)

    def get_filo_ozeti(self) -> dict[str, Any]:
        """Uçak Yönetimi ekranı için filo durum ve kapasite özetini SQL ile hesaplar."""
        sql = """
        SELECT
            COUNT(*) AS toplam_ucak,
            COUNT(CASE WHEN u.durum = 'AKTIF' THEN 1 END) AS aktif_ucak,
            COUNT(CASE WHEN u.durum = 'BAKIMDA' THEN 1 END) AS bakimda_ucak,
            COUNT(CASE WHEN u.durum = 'HIZMET_DISI' THEN 1 END) AS hizmet_disi_ucak,
            COALESCE(SUM((SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id)), 0) AS toplam_koltuk
        FROM UCAK u
        """
        return self.db.fetch_one(sql) or {}

    def update_ucak_durum(self, ucak_id: int, durum: str) -> int:
        sql = "UPDATE UCAK SET durum = ? WHERE ucak_id = ?"
        _, rowcount = self.db.execute_write(sql, (durum.strip().upper(), ucak_id))
        return rowcount

    def list_ucak_seferleri(self, ucak_id: int) -> list[dict[str, Any]]:
        """Belirli bir uçağa atanmış seferleri kronolojik olarak getirir."""
        sql = """
        SELECT
            s.sefer_id,
            tu.ucus_no,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            s.planli_kalkis,
            s.planli_varis,
            s.durum,
            (SELECT COUNT(*) FROM BILET b WHERE b.sefer_id = s.sefer_id AND b.durum NOT IN ('IPTAL', 'IADE')) AS satilan_bilet
        FROM SEFER s
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        WHERE s.ucak_id = ?
        ORDER BY s.planli_kalkis DESC
        """
        return self.db.fetch_all(sql, (ucak_id,))

    def add_ucak(self, ucak_tipi_id: int, kuyruk_kodu: str, durum: str = "AKTIF") -> int:
        sql = """
        INSERT INTO UCAK (ucak_tipi_id, kuyruk_kodu, durum)
        VALUES (?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (ucak_tipi_id, kuyruk_kodu.strip().upper(), durum.strip().upper()),
        )
        return last_id

    def update_ucak(
        self,
        ucak_id: int,
        ucak_tipi_id: int,
        kuyruk_kodu: str,
        durum: str,
    ) -> int:
        sql = """
        UPDATE UCAK
        SET ucak_tipi_id = ?, kuyruk_kodu = ?, durum = ?
        WHERE ucak_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (ucak_tipi_id, kuyruk_kodu.strip().upper(), durum.strip().upper(), ucak_id),
        )
        return rowcount

    def delete_ucak(self, ucak_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM UCAK WHERE ucak_id = ?",
            (ucak_id,),
        )
        return rowcount

    # =========================================================================
    # 5. SEFER YÖNETİMİ (SEFER)
    # =========================================================================

    def list_seferler(
        self,
        search: str = "",
        durum: str | None = None,
        kalkis_iata: str | None = None,
        varis_iata: str | None = None,
        ucak_id: int | None = None,
        tarih_baslangic: str = "",
        tarih_bitis: str = "",
        guzergah: str | None = None,
        ucak_tipi: str | None = None,
    ) -> list[dict[str, Any]]:
        """Seferleri tablo sütunlarıyla birebir uyumlu kriterlere göre SQL ile listeler."""
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(tu.ucus_no LIKE ? OR hk.iata_kodu LIKE ? OR hv.iata_kodu LIKE ? "
                "OR (hk.iata_kodu || ' -> ' || hv.iata_kodu) LIKE ? "
                "OR u.kuyruk_kodu LIKE ? OR ut.tip_kodu LIKE ?)"
            )
            params.extend([like_val] * 6)

        if durum and durum != "Tümü":
            conditions.append("s.durum = ?")
            params.append(durum)

        if kalkis_iata and kalkis_iata != "Tümü":
            conditions.append("hk.iata_kodu = ?")
            params.append(kalkis_iata)

        if varis_iata and varis_iata != "Tümü":
            conditions.append("hv.iata_kodu = ?")
            params.append(varis_iata)

        if guzergah and guzergah != "Tümü":
            conditions.append("(hk.iata_kodu || ' -> ' || hv.iata_kodu) = ?")
            params.append(guzergah)

        if ucak_id is not None:
            conditions.append("s.ucak_id = ?")
            params.append(ucak_id)

        if ucak_tipi and ucak_tipi != "Tümü":
            conditions.append("ut.tip_kodu = ?")
            params.append(ucak_tipi)

        if tarih_baslangic.strip():
            conditions.append("substr(s.planli_kalkis, 1, 10) >= ?")
            params.append(tarih_baslangic.strip())

        if tarih_bitis.strip():
            conditions.append("substr(s.planli_kalkis, 1, 10) <= ?")
            params.append(tarih_bitis.strip())

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            s.sefer_id,
            s.tarifeli_ucus_id,
            tu.ucus_no,
            hk.iata_kodu AS kalkis_iata,
            hv.iata_kodu AS varis_iata,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            s.ucak_id,
            u.kuyruk_kodu,
            ut.tip_kodu AS ucak_tipi,
            s.planli_kalkis,
            s.planli_varis,
            s.checkin_acilis,
            s.checkin_kapanis,
            s.durum,
            (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id) AS kapasite,
            (SELECT COUNT(*) FROM BILET b WHERE b.sefer_id = s.sefer_id AND b.durum NOT IN ('IPTAL', 'IADE')) AS satilan_bilet
        FROM SEFER s
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        JOIN UCAK u ON u.ucak_id = s.ucak_id
        JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = u.ucak_tipi_id
        {where_clause}
        ORDER BY s.planli_kalkis DESC, s.sefer_id DESC
        """
        return self.db.fetch_all(sql, params)

    def get_sefer_by_id(self, sefer_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT
            s.sefer_id,
            s.tarifeli_ucus_id,
            tu.ucus_no,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            s.ucak_id,
            u.kuyruk_kodu,
            s.planli_kalkis,
            s.planli_varis,
            s.checkin_acilis,
            s.checkin_kapanis,
            s.durum
        FROM SEFER s
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        JOIN UCAK u ON u.ucak_id = s.ucak_id
        WHERE s.sefer_id = ?
        """
        return self.db.fetch_one(sql, (sefer_id,))

    def add_sefer(
        self,
        tarifeli_ucus_id: int,
        ucak_id: int,
        planli_kalkis: str,
        planli_varis: str,
        checkin_acilis: str,
        checkin_kapanis: str,
        durum: str = "PLANLANDI",
    ) -> int:
        sql = """
        INSERT INTO SEFER (
            tarifeli_ucus_id,
            ucak_id,
            planli_kalkis,
            planli_varis,
            checkin_acilis,
            checkin_kapanis,
            durum
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (
                tarifeli_ucus_id,
                ucak_id,
                planli_kalkis.strip(),
                planli_varis.strip(),
                checkin_acilis.strip(),
                checkin_kapanis.strip(),
                durum.strip().upper(),
            ),
        )
        return last_id

    def update_sefer(
        self,
        sefer_id: int,
        tarifeli_ucus_id: int,
        ucak_id: int,
        planli_kalkis: str,
        planli_varis: str,
        checkin_acilis: str,
        checkin_kapanis: str,
        durum: str,
    ) -> int:
        sql = """
        UPDATE SEFER
        SET tarifeli_ucus_id = ?,
            ucak_id = ?,
            planli_kalkis = ?,
            planli_varis = ?,
            checkin_acilis = ?,
            checkin_kapanis = ?,
            durum = ?
        WHERE sefer_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (
                tarifeli_ucus_id,
                ucak_id,
                planli_kalkis.strip(),
                planli_varis.strip(),
                checkin_acilis.strip(),
                checkin_kapanis.strip(),
                durum.strip().upper(),
                sefer_id,
            ),
        )
        return rowcount

    def update_sefer_durum(self, sefer_id: int, durum: str) -> int:
        sql = "UPDATE SEFER SET durum = ? WHERE sefer_id = ?"
        _, rowcount = self.db.execute_write(sql, (durum.strip().upper(), sefer_id))
        return rowcount

    def delete_sefer(self, sefer_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM SEFER WHERE sefer_id = ?",
            (sefer_id,),
        )
        return rowcount

    def list_musait_koltuklar(
        self,
        sefer_id: int,
        kabin_sinifi: str | None = None,
    ) -> list[dict[str, Any]]:
        """Belirli bir sefer için atanmamış (müsait) koltukları vw_musait_koltuklar görünümünden getirir."""
        conditions = ["sefer_id = ?"]
        params: list[Any] = [sefer_id]

        if kabin_sinifi and kabin_sinifi != "Tümü":
            conditions.append("kabin_sinifi = ?")
            params.append(kabin_sinifi)

        sql = f"""
        SELECT
            sefer_id,
            ucus_no,
            planli_kalkis,
            koltuk_id,
            koltuk_no,
            kabin_sinifi
        FROM vw_musait_koltuklar
        WHERE {' AND '.join(conditions)}
        ORDER BY CAST(koltuk_no AS INTEGER) ASC, koltuk_no ASC
        """
        return self.db.fetch_all(sql, params)

    # =========================================================================
    # 6. YOLCU YÖNETİMİ (YOLCU)
    # =========================================================================

    def list_yolcular(
        self,
        search: str = "",
        dogum_yili_min: int | None = None,
        dogum_yili_max: int | None = None,
        sadece_aktif_biletli: bool = False,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(y.ad LIKE ? OR y.soyad LIKE ? OR (y.ad || ' ' || y.soyad) LIKE ? OR COALESCE(y.e_posta, '') LIKE ?)"
            )
            params.extend([like_val, like_val, like_val, like_val])

        if dogum_yili_min is not None:
            conditions.append("CAST(substr(y.dogum_tarihi, 1, 4) AS INTEGER) >= ?")
            params.append(dogum_yili_min)

        if dogum_yili_max is not None:
            conditions.append("CAST(substr(y.dogum_tarihi, 1, 4) AS INTEGER) <= ?")
            params.append(dogum_yili_max)

        if sadece_aktif_biletli:
            conditions.append(
                "EXISTS (SELECT 1 FROM BILET b WHERE b.yolcu_id = y.yolcu_id AND b.durum NOT IN ('IPTAL', 'IADE'))"
            )

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            y.yolcu_id,
            y.ad,
            y.soyad,
            y.dogum_tarihi,
            COALESCE(y.e_posta, '') AS e_posta,
            (SELECT COUNT(*) FROM BILET b WHERE b.yolcu_id = y.yolcu_id) AS toplam_bilet,
            (SELECT COUNT(*) FROM BILET b WHERE b.yolcu_id = y.yolcu_id AND b.durum NOT IN ('IPTAL', 'IADE')) AS aktif_bilet
        FROM YOLCU y
        {where_clause}
        ORDER BY y.soyad ASC, y.ad ASC
        """
        return self.db.fetch_all(sql, params)

    def add_yolcu(
        self,
        ad: str,
        soyad: str,
        dogum_tarihi: str,
        e_posta: str | None = None,
    ) -> int:
        sql = """
        INSERT INTO YOLCU (ad, soyad, dogum_tarihi, e_posta)
        VALUES (?, ?, ?, ?)
        """
        temiz_eposta = e_posta.strip() if e_posta and e_posta.strip() else None
        last_id, _ = self.db.execute_write(
            sql,
            (ad.strip(), soyad.strip(), dogum_tarihi.strip(), temiz_eposta),
        )
        return last_id

    def update_yolcu(
        self,
        yolcu_id: int,
        ad: str,
        soyad: str,
        dogum_tarihi: str,
        e_posta: str | None = None,
    ) -> int:
        sql = """
        UPDATE YOLCU
        SET ad = ?, soyad = ?, dogum_tarihi = ?, e_posta = ?
        WHERE yolcu_id = ?
        """
        temiz_eposta = e_posta.strip() if e_posta and e_posta.strip() else None
        _, rowcount = self.db.execute_write(
            sql,
            (ad.strip(), soyad.strip(), dogum_tarihi.strip(), temiz_eposta, yolcu_id),
        )
        return rowcount

    def delete_yolcu(self, yolcu_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM YOLCU WHERE yolcu_id = ?",
            (yolcu_id,),
        )
        return rowcount

    def list_yolcu_bilet_gecmisi(self, yolcu_id: int) -> list[dict[str, Any]]:
        sql = """
        SELECT
            rz.pnr_kodu,
            b.bilet_id,
            COALESCE(b.bilet_no, '-') AS bilet_no,
            tu.ucus_no,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            s.planli_kalkis,
            b.durum,
            COALESCE(k.koltuk_no, '-') AS koltuk_no,
            b.tutar,
            b.para_birimi
        FROM BILET b
        JOIN REZERVASYON rz ON rz.rezervasyon_id = b.rezervasyon_id
        JOIN SEFER s ON s.sefer_id = b.sefer_id
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        LEFT JOIN KOLTUK_ATAMA ka ON ka.bilet_id = b.bilet_id
        LEFT JOIN KOLTUK k ON k.koltuk_id = ka.koltuk_id
        WHERE b.yolcu_id = ?
        ORDER BY s.planli_kalkis DESC, b.bilet_id DESC
        """
        return self.db.fetch_all(sql, (yolcu_id,))

    # =========================================================================
    # 7. REZERVASYON VE BİLET YÖNETİMİ (REZERVASYON, BILET)
    # =========================================================================

    def list_rezervasyonlar(self, search: str = "") -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append("(rz.pnr_kodu LIKE ? OR rz.olusturma_zamani LIKE ?)")
            params.extend([like_val, like_val])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            rz.rezervasyon_id,
            rz.pnr_kodu,
            rz.olusturma_zamani,
            COUNT(b.bilet_id) AS bilet_sayisi
        FROM REZERVASYON rz
        LEFT JOIN BILET b ON b.rezervasyon_id = rz.rezervasyon_id
        {where_clause}
        GROUP BY rz.rezervasyon_id
        ORDER BY rz.olusturma_zamani DESC, rz.rezervasyon_id DESC
        """
        return self.db.fetch_all(sql, params)

    def add_rezervasyon(self, pnr_kodu: str, olusturma_zamani: str) -> int:
        sql = """
        INSERT INTO REZERVASYON (pnr_kodu, olusturma_zamani)
        VALUES (?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (pnr_kodu.strip().upper(), olusturma_zamani.strip()),
        )
        return last_id

    def delete_rezervasyon(self, rezervasyon_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM REZERVASYON WHERE rezervasyon_id = ?",
            (rezervasyon_id,),
        )
        return rowcount

    def list_biletler(
        self,
        search: str = "",
        durum: str | None = None,
        sefer_id: int | None = None,
        para_birimi: str | None = None,
        min_tutar: float | None = None,
        max_tutar: float | None = None,
        ucus_no: str | None = None,
        guzergah: str | None = None,
    ) -> list[dict[str, Any]]:
        """Biletleri tablo sütunlarıyla uyumlu PNR, yolcu, uçuş, güzergah, durum, para birimi ve tutar kriterlerine göre filtreler."""
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(rz.pnr_kodu LIKE ? OR COALESCE(b.bilet_no, '') LIKE ? "
                "OR (y.ad || ' ' || y.soyad) LIKE ? OR tu.ucus_no LIKE ? "
                "OR hk.iata_kodu LIKE ? OR hv.iata_kodu LIKE ? "
                "OR (hk.iata_kodu || ' -> ' || hv.iata_kodu) LIKE ? "
                "OR COALESCE(k.koltuk_no, '') LIKE ?)"
            )
            params.extend([like_val] * 8)

        if durum and durum != "Tümü":
            conditions.append("b.durum = ?")
            params.append(durum)

        if sefer_id is not None:
            conditions.append("b.sefer_id = ?")
            params.append(sefer_id)

        if ucus_no and ucus_no != "Tümü":
            conditions.append("tu.ucus_no = ?")
            params.append(ucus_no)

        if guzergah and guzergah != "Tümü":
            conditions.append("(hk.iata_kodu || ' -> ' || hv.iata_kodu) = ?")
            params.append(guzergah)

        if para_birimi and para_birimi != "Tümü":
            conditions.append("b.para_birimi = ?")
            params.append(para_birimi)

        if min_tutar is not None:
            conditions.append("b.tutar >= ?")
            params.append(min_tutar)

        if max_tutar is not None:
            conditions.append("b.tutar <= ?")
            params.append(max_tutar)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            b.bilet_id,
            b.rezervasyon_id,
            rz.pnr_kodu,
            COALESCE(b.bilet_no, '') AS bilet_no,
            b.yolcu_id,
            y.ad || ' ' || y.soyad AS yolcu_adi,
            b.sefer_id,
            tu.ucus_no,
            hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
            s.planli_kalkis,
            b.durum,
            COALESCE(b.satis_zamani, '') AS satis_zamani,
            b.tutar,
            b.para_birimi,
            b.bagaj_hakki_kg,
            b.fazla_kg_ucreti,
            COALESCE(k.koltuk_no, '-') AS koltuk_no,
            ROUND(vbh.bagaj_asim_ucreti, 2) AS bagaj_asim_ucreti,
            ROUND(b.tutar + vbh.bagaj_asim_ucreti, 2) AS genel_toplam
        FROM BILET b
        JOIN REZERVASYON rz ON rz.rezervasyon_id = b.rezervasyon_id
        JOIN YOLCU y ON y.yolcu_id = b.yolcu_id
        JOIN SEFER s ON s.sefer_id = b.sefer_id
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        JOIN ROTA r ON r.rota_id = tu.rota_id
        JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
        JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
        LEFT JOIN KOLTUK_ATAMA ka ON ka.bilet_id = b.bilet_id
        LEFT JOIN KOLTUK k ON k.koltuk_id = ka.koltuk_id
        LEFT JOIN vw_bilet_bagaj_hesap vbh ON vbh.bilet_id = b.bilet_id
        {where_clause}
        ORDER BY b.bilet_id DESC
        """
        return self.db.fetch_all(sql, params)

    def get_bilet_by_id(self, bilet_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT
            b.*,
            rz.pnr_kodu,
            y.ad || ' ' || y.soyad AS yolcu_adi,
            tu.ucus_no,
            s.planli_kalkis,
            s.checkin_acilis,
            s.checkin_kapanis
        FROM BILET b
        JOIN REZERVASYON rz ON rz.rezervasyon_id = b.rezervasyon_id
        JOIN YOLCU y ON y.yolcu_id = b.yolcu_id
        JOIN SEFER s ON s.sefer_id = b.sefer_id
        JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
        WHERE b.bilet_id = ?
        """
        return self.db.fetch_one(sql, (bilet_id,))

    def create_rezervasyon_ve_bilet(
        self,
        pnr_kodu: str,
        yolcu_id: int,
        sefer_id: int,
        bilet_no: str | None,
        durum: str,
        satis_zamani: str | None,
        tutar: float,
        para_birimi: str,
        bagaj_hakki_kg: float,
        fazla_kg_ucreti: float,
        olusturma_zamani: str,
    ) -> int:
        """
        PNR kodu veritabanında mevcutsa ilgili rezervasyona bağlar; yoksa yeni REZERVASYON oluşturur
        ve ardından tek bir atomik işlem (transaction) içinde BILET kaydını ekler.
        """
        temiz_pnr = pnr_kodu.strip().upper()
        temiz_bilet_no = bilet_no.strip().upper() if bilet_no and bilet_no.strip() else None
        temiz_satis = satis_zamani.strip() if satis_zamani and satis_zamani.strip() else None

        with self.db.transaction() as conn:
            mevcut = conn.execute(
                "SELECT rezervasyon_id FROM REZERVASYON WHERE pnr_kodu = ?",
                (temiz_pnr,),
            ).fetchone()

            if mevcut is not None:
                rezervasyon_id = int(mevcut["rezervasyon_id"])
            else:
                rezervasyon_id, _ = self.db.execute_write(
                    "INSERT INTO REZERVASYON (pnr_kodu, olusturma_zamani) VALUES (?, ?)",
                    (temiz_pnr, olusturma_zamani.strip()),
                    conn=conn,
                )

            bilet_id, _ = self.db.execute_write(
                """
                INSERT INTO BILET (
                    rezervasyon_id,
                    yolcu_id,
                    sefer_id,
                    bilet_no,
                    durum,
                    satis_zamani,
                    tutar,
                    para_birimi,
                    bagaj_hakki_kg,
                    fazla_kg_ucreti
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rezervasyon_id,
                    yolcu_id,
                    sefer_id,
                    temiz_bilet_no,
                    durum.strip().upper(),
                    temiz_satis,
                    float(tutar),
                    para_birimi.strip().upper(),
                    float(bagaj_hakki_kg),
                    float(fazla_kg_ucreti),
                ),
                conn=conn,
            )
            return bilet_id

    def update_bilet(
        self,
        bilet_id: int,
        bilet_no: str | None,
        durum: str,
        tutar: float,
        para_birimi: str,
        bagaj_hakki_kg: float,
        fazla_kg_ucreti: float,
    ) -> int:
        temiz_bilet_no = bilet_no.strip().upper() if bilet_no and bilet_no.strip() else None
        sql = """
        UPDATE BILET
        SET bilet_no = ?,
            durum = ?,
            tutar = ?,
            para_birimi = ?,
            bagaj_hakki_kg = ?,
            fazla_kg_ucreti = ?
        WHERE bilet_id = ?
        """
        _, rowcount = self.db.execute_write(
            sql,
            (
                temiz_bilet_no,
                durum.strip().upper(),
                float(tutar),
                para_birimi.strip().upper(),
                float(bagaj_hakki_kg),
                float(fazla_kg_ucreti),
                bilet_id,
            ),
        )
        return rowcount

    def cancel_bilet(self, bilet_id: int, yeni_durum: str = "IPTAL") -> int:
        """Bileti IPTAL veya IADE durumuna alır (trigger otomatik olarak koltuk atamasını temizler)."""
        sql = "UPDATE BILET SET durum = ? WHERE bilet_id = ?"
        _, rowcount = self.db.execute_write(sql, (yeni_durum.strip().upper(), bilet_id))
        return rowcount

    def delete_bilet(self, bilet_id: int, bagimlilari_sil: bool = False) -> int:
        """
        Bilet kaydını siler. bagimlilari_sil=True ise önce bağlı BAGAJ, CHECK_IN ve KOLTUK_ATAMA
        kayıtlarını atomik işlem içinde temizler.
        """
        if not bagimlilari_sil:
            _, rowcount = self.db.execute_write(
                "DELETE FROM BILET WHERE bilet_id = ?",
                (bilet_id,),
            )
            return rowcount

        with self.db.transaction() as conn:
            self.db.execute_write("DELETE FROM BAGAJ WHERE bilet_id = ?", (bilet_id,), conn=conn)
            self.db.execute_write("DELETE FROM CHECK_IN WHERE bilet_id = ?", (bilet_id,), conn=conn)
            self.db.execute_write(
                "DELETE FROM KOLTUK_ATAMA WHERE bilet_id = ?",
                (bilet_id,),
                conn=conn,
            )
            _, rowcount = self.db.execute_write(
                "DELETE FROM BILET WHERE bilet_id = ?",
                (bilet_id,),
                conn=conn,
            )
            return rowcount

    # =========================================================================
    # 8. CHECK-IN, KOLTUK ATAMA VE BAGAJ (KOLTUK_ATAMA, CHECK_IN, BAGAJ)
    # =========================================================================

    def list_operasyon_ozeti(
        self,
        search: str = "",
        sefer_id: int | None = None,
        kabin_sinifi: str | None = None,
        checkin_durumu: str | None = None,
        ucus_no: str | None = None,
        bilet_durumu: str | None = None,
        bagaj_asimi: str | None = None,
    ) -> list[dict[str, Any]]:
        """Check-in, koltuk ve bagaj operasyon ekranı için vw_yolcu_bilet_ozet tabanlı sorgu."""
        conditions: list[str] = []
        params: list[Any] = []

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(o.pnr_kodu LIKE ? OR COALESCE(o.bilet_no, '') LIKE ? "
                "OR o.yolcu_adi LIKE ? OR o.ucus_no LIKE ? OR o.guzergah LIKE ? "
                "OR COALESCE(o.koltuk_no, '') LIKE ? OR COALESCE(o.binis_kodu, '') LIKE ?)"
            )
            params.extend([like_val] * 7)

        if sefer_id is not None:
            conditions.append("b.sefer_id = ?")
            params.append(sefer_id)

        if ucus_no and ucus_no != "Tümü":
            conditions.append("o.ucus_no = ?")
            params.append(ucus_no)

        if kabin_sinifi and kabin_sinifi != "Tümü":
            conditions.append("o.kabin_sinifi = ?")
            params.append(kabin_sinifi)

        if bilet_durumu and bilet_durumu != "Tümü":
            conditions.append("o.bilet_durumu = ?")
            params.append(bilet_durumu)

        if checkin_durumu == "Check-in Yapıldı":
            conditions.append("o.binis_kodu IS NOT NULL")
        elif checkin_durumu == "Check-in Bekliyor":
            conditions.append("o.binis_kodu IS NULL AND o.bilet_durumu NOT IN ('IPTAL', 'IADE')")

        if bagaj_asimi == "Aşım Var":
            conditions.append("o.asim_kg > 0")
        elif bagaj_asimi == "Aşım Yok":
            conditions.append("o.asim_kg = 0")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            o.bilet_id,
            b.sefer_id,
            o.pnr_kodu,
            COALESCE(o.bilet_no, '-') AS bilet_no,
            o.yolcu_adi,
            o.ucus_no,
            o.guzergah,
            o.planli_kalkis,
            COALESCE(o.koltuk_no, '-') AS koltuk_no,
            COALESCE(o.kabin_sinifi, '-') AS kabin_sinifi,
            o.bilet_durumu,
            COALESCE(o.binis_kodu, '-') AS binis_kodu,
            o.toplam_bagaj_kg,
            o.asim_kg,
            o.bagaj_asim_ucreti,
            o.genel_toplam,
            o.para_birimi
        FROM vw_yolcu_bilet_ozet o
        JOIN BILET b ON b.bilet_id = o.bilet_id
        {where_clause}
        ORDER BY o.planli_kalkis DESC, o.bilet_id DESC
        """
        return self.db.fetch_all(sql, params)

    def assign_or_update_koltuk(self, bilet_id: int, sefer_id: int, koltuk_id: int) -> None:
        """Bilete yeni koltuk atar; halihazırda atanmış koltuğu varsa günceller."""
        mevcut = self.db.fetch_one(
            "SELECT bilet_id FROM KOLTUK_ATAMA WHERE bilet_id = ?",
            (bilet_id,),
        )
        if mevcut is not None:
            self.db.execute_write(
                """
                UPDATE KOLTUK_ATAMA
                SET koltuk_id = ?
                WHERE bilet_id = ? AND sefer_id = ?
                """,
                (koltuk_id, bilet_id, sefer_id),
            )
        else:
            self.db.execute_write(
                """
                INSERT INTO KOLTUK_ATAMA (bilet_id, sefer_id, koltuk_id)
                VALUES (?, ?, ?)
                """,
                (bilet_id, sefer_id, koltuk_id),
            )

    def remove_koltuk_atama(self, bilet_id: int) -> int:
        checkin = self.db.fetch_one(
            "SELECT bilet_id FROM CHECK_IN WHERE bilet_id = ?",
            (bilet_id,),
        )
        if checkin is not None:
            raise DatabaseError(
                "Check-in yapılmış bir biletin koltuk ataması kaldırılamaz. "
                "Önce check-in işlemini iptal ediniz."
            )
        _, rowcount = self.db.execute_write(
            "DELETE FROM KOLTUK_ATAMA WHERE bilet_id = ?",
            (bilet_id,),
        )
        return rowcount

    def perform_checkin(self, bilet_id: int, islem_zamani: str, binis_kodu: str) -> None:
        """
        CHECK_IN tablosuna kayıt ekler.
        Veritabanı trigger'ları bilet durumunu, koltuk atamasını ve check-in zaman penceresini
        doğrular; işlem başarılı olunca BILET.durum alanını otomatik 'CHECK_IN' yapar.
        """
        sql = """
        INSERT INTO CHECK_IN (bilet_id, islem_zamani, binis_kodu)
        VALUES (?, ?, ?)
        """
        self.db.execute_write(
            sql,
            (bilet_id, islem_zamani.strip(), binis_kodu.strip().upper()),
        )

    def cancel_checkin(self, bilet_id: int) -> int:
        """CHECK_IN kaydını siler ve bilet durumunu KESILDI durumuna döndürür."""
        with self.db.transaction() as conn:
            _, rowcount = self.db.execute_write(
                "DELETE FROM CHECK_IN WHERE bilet_id = ?",
                (bilet_id,),
                conn=conn,
            )
            if rowcount > 0:
                self.db.execute_write(
                    "UPDATE BILET SET durum = 'KESILDI' WHERE bilet_id = ? AND durum = 'CHECK_IN'",
                    (bilet_id,),
                    conn=conn,
                )
            return rowcount

    def list_bagajlar(
        self,
        bilet_id: int | None = None,
        search: str = "",
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if bilet_id is not None:
            conditions.append("bg.bilet_id = ?")
            params.append(bilet_id)

        if search.strip():
            like_val = f"%{search.strip()}%"
            conditions.append(
                "(bg.etiket_no LIKE ? OR COALESCE(b.bilet_no, '') LIKE ? "
                "OR rz.pnr_kodu LIKE ? OR (y.ad || ' ' || y.soyad) LIKE ?)"
            )
            params.extend([like_val] * 4)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT
            bg.bagaj_id,
            bg.bilet_id,
            rz.pnr_kodu,
            COALESCE(b.bilet_no, '-') AS bilet_no,
            y.ad || ' ' || y.soyad AS yolcu_adi,
            bg.etiket_no,
            bg.agirlik_kg
        FROM BAGAJ bg
        JOIN BILET b ON b.bilet_id = bg.bilet_id
        JOIN REZERVASYON rz ON rz.rezervasyon_id = b.rezervasyon_id
        JOIN YOLCU y ON y.yolcu_id = b.yolcu_id
        {where_clause}
        ORDER BY bg.bagaj_id DESC
        """
        return self.db.fetch_all(sql, params)

    def get_bilet_bagaj_ozeti(self, bilet_id: int) -> dict[str, Any] | None:
        sql = """
        SELECT
            bilet_id,
            bilet_no,
            bagaj_hakki_kg,
            fazla_kg_ucreti,
            bagaj_adedi,
            toplam_bagaj_kg,
            asim_kg,
            bagaj_asim_ucreti,
            para_birimi
        FROM vw_bilet_bagaj_hesap
        WHERE bilet_id = ?
        """
        return self.db.fetch_one(sql, (bilet_id,))

    def add_bagaj(self, bilet_id: int, etiket_no: str, agirlik_kg: float) -> int:
        sql = """
        INSERT INTO BAGAJ (bilet_id, etiket_no, agirlik_kg)
        VALUES (?, ?, ?)
        """
        last_id, _ = self.db.execute_write(
            sql,
            (bilet_id, etiket_no.strip().upper(), float(agirlik_kg)),
        )
        return last_id

    def delete_bagaj(self, bagaj_id: int) -> int:
        _, rowcount = self.db.execute_write(
            "DELETE FROM BAGAJ WHERE bagaj_id = ?",
            (bagaj_id,),
        )
        return rowcount
