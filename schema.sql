PRAGMA foreign_keys = ON;
PRAGMA encoding = 'UTF-8';

CREATE TABLE HAVALIMANI
(
    havalimani_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    iata_kodu       CHAR(3) NOT NULL UNIQUE CHECK (length(iata_kodu) = 3 AND iata_kodu = upper(iata_kodu)),
    ad              VARCHAR(120) NOT NULL,
    sehir           VARCHAR(80) NOT NULL,
    ulke_kodu       CHAR(2) NOT NULL CHECK (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu)),
    saat_dilimi     VARCHAR(64) NOT NULL
);

CREATE TABLE ROTA
(
    rota_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    kalkis_havalimani_id    INTEGER NOT NULL,
    varis_havalimani_id     INTEGER NOT NULL,
    FOREIGN KEY (kalkis_havalimani_id) REFERENCES HAVALIMANI(havalimani_id),
    FOREIGN KEY (varis_havalimani_id) REFERENCES HAVALIMANI(havalimani_id),
    CHECK (kalkis_havalimani_id != varis_havalimani_id),
    UNIQUE (kalkis_havalimani_id, varis_havalimani_id)
);

CREATE TABLE TARIFELI_UCUS
(
    tarifeli_ucus_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    rota_id             INTEGER NOT NULL,
    ucus_no             VARCHAR(10) NOT NULL UNIQUE,
    FOREIGN KEY (rota_id) REFERENCES ROTA(rota_id)
);

CREATE TABLE UCAK_TIPI
(
    ucak_tipi_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    tip_kodu        VARCHAR(16) NOT NULL UNIQUE,
    uretici         VARCHAR(60) NOT NULL,
    model           VARCHAR(60) NOT NULL
);

CREATE TABLE UCAK
(
    ucak_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ucak_tipi_id    INTEGER NOT NULL,
    kuyruk_kodu     VARCHAR(12) NOT NULL UNIQUE,
    durum           VARCHAR(20) NOT NULL CHECK (durum IN ('AKTIF', 'BAKIMDA', 'HIZMET_DISI')),
    FOREIGN KEY (ucak_tipi_id) REFERENCES UCAK_TIPI(ucak_tipi_id)
);

CREATE TABLE KOLTUK
(
    koltuk_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ucak_tipi_id    INTEGER NOT NULL,
    koltuk_no       VARCHAR(6) NOT NULL,
    kabin_sinifi    VARCHAR(20) NOT NULL CHECK (kabin_sinifi IN ('EKONOMI', 'BUSINESS', 'FIRST')),
    FOREIGN KEY (ucak_tipi_id) REFERENCES UCAK_TIPI(ucak_tipi_id),
    UNIQUE (ucak_tipi_id, koltuk_no)
);

CREATE TABLE SEFER
(
    sefer_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tarifeli_ucus_id    INTEGER NOT NULL,
    ucak_id             INTEGER NOT NULL,
    planli_kalkis       TIMESTAMPTZ NOT NULL,
    planli_varis        TIMESTAMPTZ NOT NULL,
    checkin_acilis      TIMESTAMPTZ NOT NULL,
    checkin_kapanis     TIMESTAMPTZ NOT NULL,
    durum               VARCHAR(20) NOT NULL CHECK (durum IN ('PLANLANDI', 'CHECK_IN', 'BOARDING', 'HAVADA', 'TAMAMLANDI', 'ROTARLI', 'IPTAL')),
    FOREIGN KEY (tarifeli_ucus_id) REFERENCES TARIFELI_UCUS(tarifeli_ucus_id),
    FOREIGN KEY (ucak_id) REFERENCES UCAK(ucak_id),
    CHECK (planli_varis > planli_kalkis),
    CHECK (checkin_kapanis > checkin_acilis),
    CHECK (checkin_kapanis <= planli_kalkis),
    UNIQUE (tarifeli_ucus_id, planli_kalkis)
);

CREATE TABLE YOLCU
(
    yolcu_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ad              VARCHAR(80) NOT NULL,
    soyad           VARCHAR(80) NOT NULL,
    dogum_tarihi    DATE NOT NULL,
    e_posta         VARCHAR(254)
);

CREATE TABLE REZERVASYON
(
    rezervasyon_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    pnr_kodu            CHAR(6) NOT NULL UNIQUE CHECK (length(pnr_kodu) = 6 AND pnr_kodu = upper(pnr_kodu)),
    olusturma_zamani    TIMESTAMPTZ NOT NULL
);

CREATE TABLE BILET
(
    bilet_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    rezervasyon_id  INTEGER NOT NULL,
    yolcu_id        INTEGER NOT NULL,
    sefer_id        INTEGER NOT NULL,
    bilet_no        VARCHAR(20) UNIQUE,
    durum           VARCHAR(20) NOT NULL CHECK (durum IN ('REZERVE', 'KESILDI', 'CHECK_IN', 'UCUSTA', 'IPTAL', 'IADE')),
    satis_zamani    TIMESTAMPTZ,
    tutar           NUMERIC(12,2) NOT NULL CHECK (tutar >= 0),
    para_birimi     CHAR(3) NOT NULL CHECK (length(para_birimi) = 3),
    bagaj_hakki_kg  NUMERIC(6,2) NOT NULL CHECK (bagaj_hakki_kg >= 0),
    fazla_kg_ucreti NUMERIC(12,2) NOT NULL CHECK (fazla_kg_ucreti >= 0),
    FOREIGN KEY (rezervasyon_id) REFERENCES REZERVASYON(rezervasyon_id),
    FOREIGN KEY (yolcu_id) REFERENCES YOLCU(yolcu_id),
    FOREIGN KEY (sefer_id) REFERENCES SEFER(sefer_id),
    UNIQUE (bilet_id, sefer_id)
);

CREATE UNIQUE INDEX idx_bilet_tekil_aktif_yolcu
    ON BILET(sefer_id, yolcu_id)
    WHERE durum NOT IN ('IPTAL', 'IADE');

CREATE TABLE KOLTUK_ATAMA
(
    bilet_id    INTEGER NOT NULL PRIMARY KEY,
    sefer_id    INTEGER NOT NULL,
    koltuk_id   INTEGER NOT NULL,
    FOREIGN KEY (bilet_id, sefer_id) REFERENCES BILET(bilet_id, sefer_id),
    FOREIGN KEY (koltuk_id) REFERENCES KOLTUK(koltuk_id),
    UNIQUE (sefer_id, koltuk_id)
);

CREATE TABLE CHECK_IN
(
    bilet_id        INTEGER NOT NULL PRIMARY KEY,
    islem_zamani    TIMESTAMPTZ NOT NULL,
    binis_kodu      VARCHAR(64) NOT NULL UNIQUE,
    FOREIGN KEY (bilet_id) REFERENCES BILET(bilet_id)
);

CREATE TABLE BAGAJ
(
    bagaj_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    bilet_id    INTEGER NOT NULL,
    etiket_no   VARCHAR(20) NOT NULL UNIQUE,
    agirlik_kg  NUMERIC(6,2) NOT NULL CHECK (agirlik_kg > 0),
    FOREIGN KEY (bilet_id) REFERENCES BILET(bilet_id)
);

CREATE INDEX idx_sefer_ucak_zaman ON SEFER(ucak_id, planli_kalkis, planli_varis);
CREATE INDEX idx_bilet_rezervasyon ON BILET(rezervasyon_id);
CREATE INDEX idx_bagaj_bilet ON BAGAJ(bilet_id);

CREATE TRIGGER trg_sefer_ucak_kontrol_insert
BEFORE INSERT ON SEFER
FOR EACH ROW
WHEN NEW.durum != 'IPTAL'
BEGIN
    SELECT RAISE(ABORT, 'HATA: Bakımda veya hizmet dışı bir uçağa aktif sefer atanamaz.')
    WHERE EXISTS (
        SELECT 1 FROM UCAK WHERE ucak_id = NEW.ucak_id AND durum != 'AKTIF'
    );

    SELECT RAISE(ABORT, 'HATA: Aynı uçağın bu zaman aralığında çakışan başka bir seferi var.')
    WHERE EXISTS (
        SELECT 1 FROM SEFER s
        WHERE s.ucak_id = NEW.ucak_id
          AND s.durum != 'IPTAL'
          AND s.planli_kalkis < NEW.planli_varis
          AND s.planli_varis > NEW.planli_kalkis
    );
END;

CREATE TRIGGER trg_sefer_ucak_kontrol_update
BEFORE UPDATE OF ucak_id, planli_kalkis, planli_varis, durum ON SEFER
FOR EACH ROW
WHEN NEW.durum != 'IPTAL'
BEGIN
    SELECT RAISE(ABORT, 'HATA: Bakımda veya hizmet dışı bir uçağa aktif sefer atanamaz.')
    WHERE EXISTS (
        SELECT 1 FROM UCAK WHERE ucak_id = NEW.ucak_id AND durum != 'AKTIF'
    );

    SELECT RAISE(ABORT, 'HATA: Aynı uçağın bu zaman aralığında çakışan başka bir seferi var.')
    WHERE EXISTS (
        SELECT 1 FROM SEFER s
        WHERE s.ucak_id = NEW.ucak_id
          AND s.sefer_id != NEW.sefer_id
          AND s.durum != 'IPTAL'
          AND s.planli_kalkis < NEW.planli_varis
          AND s.planli_varis > NEW.planli_kalkis
    );
END;

CREATE TRIGGER trg_bilet_kontrol_insert
BEFORE INSERT ON BILET
FOR EACH ROW
WHEN NEW.durum NOT IN ('IPTAL', 'IADE')
BEGIN
    SELECT RAISE(ABORT, 'HATA: İptal edilmiş, havada veya tamamlanmış bir sefere bilet kesilemez.')
    WHERE EXISTS (
        SELECT 1 FROM SEFER
        WHERE sefer_id = NEW.sefer_id AND durum IN ('IPTAL', 'HAVADA', 'TAMAMLANDI')
    );
END;

CREATE TRIGGER trg_bilet_iptal_koltuk_temizle
AFTER UPDATE OF durum ON BILET
FOR EACH ROW
WHEN NEW.durum IN ('IPTAL', 'IADE')
BEGIN
    DELETE FROM KOLTUK_ATAMA WHERE bilet_id = NEW.bilet_id;
END;

CREATE TRIGGER trg_koltuk_atama_kontrol_insert
BEFORE INSERT ON KOLTUK_ATAMA
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'HATA: İptal veya iade edilmiş bir bilete koltuk atanamaz.')
    WHERE EXISTS (
        SELECT 1 FROM BILET WHERE bilet_id = NEW.bilet_id AND durum IN ('IPTAL', 'IADE')
    );

    SELECT RAISE(ABORT, 'HATA: Seçilen koltuk bu seferdeki uçağın tipine ait değildir.')
    WHERE NOT EXISTS (
        SELECT 1
        FROM SEFER s
        JOIN UCAK u ON u.ucak_id = s.ucak_id
        JOIN KOLTUK k ON k.ucak_tipi_id = u.ucak_tipi_id
        WHERE s.sefer_id = NEW.sefer_id
          AND k.koltuk_id = NEW.koltuk_id
    );
END;

CREATE TRIGGER trg_koltuk_atama_kontrol_update
BEFORE UPDATE OF sefer_id, koltuk_id ON KOLTUK_ATAMA
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'HATA: Seçilen koltuk bu seferdeki uçağın tipine ait değildir.')
    WHERE NOT EXISTS (
        SELECT 1
        FROM SEFER s
        JOIN UCAK u ON u.ucak_id = s.ucak_id
        JOIN KOLTUK k ON k.ucak_tipi_id = u.ucak_tipi_id
        WHERE s.sefer_id = NEW.sefer_id
          AND k.koltuk_id = NEW.koltuk_id
    );
END;

CREATE TRIGGER trg_checkin_kontrol_insert
BEFORE INSERT ON CHECK_IN
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'HATA: Yalnızca KESILDI durumundaki biletler için check-in yapılabilir.')
    WHERE NOT EXISTS (
        SELECT 1 FROM BILET WHERE bilet_id = NEW.bilet_id AND durum = 'KESILDI'
    );

    SELECT RAISE(ABORT, 'HATA: Bu bilet için önce KOLTUK_ATAMA yapılmalıdır.')
    WHERE NOT EXISTS (
        SELECT 1 FROM KOLTUK_ATAMA WHERE bilet_id = NEW.bilet_id
    );

    SELECT RAISE(ABORT, 'HATA: Sefer check-in işlemine açık değil veya check-in zaman penceresi dışındasınız.')
    WHERE NOT EXISTS (
        SELECT 1
        FROM BILET b
        JOIN SEFER s ON s.sefer_id = b.sefer_id
        WHERE b.bilet_id = NEW.bilet_id
          AND s.durum IN ('PLANLANDI', 'CHECK_IN', 'BOARDING', 'ROTARLI')
          AND NEW.islem_zamani >= s.checkin_acilis
          AND NEW.islem_zamani <= s.checkin_kapanis
    );
END;

CREATE TRIGGER trg_checkin_sonrasi_bilet_guncelle
AFTER INSERT ON CHECK_IN
FOR EACH ROW
BEGIN
    UPDATE BILET
    SET durum = 'CHECK_IN'
    WHERE bilet_id = NEW.bilet_id;
END;

CREATE TRIGGER trg_bagaj_kontrol_insert
BEFORE INSERT ON BAGAJ
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'HATA: İptal veya iade edilmiş bir bilete bagaj eklenemez.')
    WHERE EXISTS (
        SELECT 1 FROM BILET WHERE bilet_id = NEW.bilet_id AND durum IN ('IPTAL', 'IADE')
    );
END;

CREATE VIEW vw_bilet_bagaj_hesap AS
SELECT
    b.bilet_id,
    b.bilet_no,
    b.sefer_id,
    b.bagaj_hakki_kg,
    b.fazla_kg_ucreti,
    COUNT(bg.bagaj_id) AS bagaj_adedi,
    ROUND(COALESCE(SUM(bg.agirlik_kg), 0.0), 2) AS toplam_bagaj_kg,
    ROUND(MAX(0.0, COALESCE(SUM(bg.agirlik_kg), 0.0) - b.bagaj_hakki_kg), 2) AS asim_kg,
    ROUND(MAX(0.0, COALESCE(SUM(bg.agirlik_kg), 0.0) - b.bagaj_hakki_kg) * b.fazla_kg_ucreti, 2) AS bagaj_asim_ucreti,
    b.para_birimi
FROM BILET b
LEFT JOIN BAGAJ bg ON bg.bilet_id = b.bilet_id
GROUP BY b.bilet_id;

CREATE VIEW vw_sefer_doluluk_ve_gelir AS
SELECT
    s.sefer_id,
    tu.ucus_no,
    hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
    s.planli_kalkis,
    s.planli_varis,
    s.durum AS sefer_durumu,
    u.kuyruk_kodu,
    ut.tip_kodu AS ucak_tipi,
    (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id) AS toplam_kapasite,
    COUNT(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN 1 END) AS satilan_bilet_sayisi,
    COUNT(CASE WHEN b.durum IN ('CHECK_IN', 'UCUSTA') THEN 1 END) AS checkin_yolcu_sayisi,
    (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id)
        - COUNT(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN 1 END) AS bos_koltuk_sayisi,
    ROUND(
        CASE
            WHEN (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id) > 0
            THEN (COUNT(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN 1 END) * 100.0)
                 / (SELECT COUNT(*) FROM KOLTUK k WHERE k.ucak_tipi_id = u.ucak_tipi_id)
            ELSE 0.0
        END, 2
    ) AS doluluk_orani_yuzde,
    ROUND(COALESCE(SUM(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN b.tutar ELSE 0.0 END), 0.0), 2) AS bilet_geliri,
    ROUND(COALESCE(SUM(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN vbh.bagaj_asim_ucreti ELSE 0.0 END), 0.0), 2) AS bagaj_asim_geliri,
    ROUND(COALESCE(SUM(CASE WHEN b.durum NOT IN ('IPTAL', 'IADE') THEN b.tutar + vbh.bagaj_asim_ucreti ELSE 0.0 END), 0.0), 2) AS toplam_gelir
FROM SEFER s
JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
JOIN ROTA r ON r.rota_id = tu.rota_id
JOIN HAVALIMANI hk ON hk.havalimani_id = r.kalkis_havalimani_id
JOIN HAVALIMANI hv ON hv.havalimani_id = r.varis_havalimani_id
JOIN UCAK u ON u.ucak_id = s.ucak_id
JOIN UCAK_TIPI ut ON ut.ucak_tipi_id = u.ucak_tipi_id
LEFT JOIN BILET b ON b.sefer_id = s.sefer_id
LEFT JOIN vw_bilet_bagaj_hesap vbh ON vbh.bilet_id = b.bilet_id
GROUP BY s.sefer_id;

CREATE VIEW vw_musait_koltuklar AS
SELECT
    s.sefer_id,
    tu.ucus_no,
    s.planli_kalkis,
    k.koltuk_id,
    k.koltuk_no,
    k.kabin_sinifi
FROM SEFER s
JOIN TARIFELI_UCUS tu ON tu.tarifeli_ucus_id = s.tarifeli_ucus_id
JOIN UCAK u ON u.ucak_id = s.ucak_id
JOIN KOLTUK k ON k.ucak_tipi_id = u.ucak_tipi_id
WHERE s.durum IN ('PLANLANDI', 'CHECK_IN', 'BOARDING', 'ROTARLI')
  AND NOT EXISTS (
      SELECT 1 FROM KOLTUK_ATAMA ka
      WHERE ka.sefer_id = s.sefer_id AND ka.koltuk_id = k.koltuk_id
  );

CREATE VIEW vw_yolcu_bilet_ozet AS
SELECT
    rz.pnr_kodu,
    b.bilet_id,
    b.bilet_no,
    y.ad || ' ' || y.soyad AS yolcu_adi,
    tu.ucus_no,
    hk.iata_kodu || ' -> ' || hv.iata_kodu AS guzergah,
    s.planli_kalkis,
    k.koltuk_no,
    k.kabin_sinifi,
    b.durum AS bilet_durumu,
    ci.binis_kodu,
    vbh.toplam_bagaj_kg,
    vbh.asim_kg,
    vbh.bagaj_asim_ucreti,
    ROUND(b.tutar + vbh.bagaj_asim_ucreti, 2) AS genel_toplam,
    b.para_birimi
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
LEFT JOIN CHECK_IN ci ON ci.bilet_id = b.bilet_id
LEFT JOIN vw_bilet_bagaj_hesap vbh ON vbh.bilet_id = b.bilet_id;
