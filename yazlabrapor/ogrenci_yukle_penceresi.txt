# -*- coding: utf-8 -*-
# Ogrenci Excel -> PostgreSQL (bilgisayar şeması) toplu yükleme penceresi
# PySide6 + psycopg2
#
# Özellikler:
# - Esnek sütun eşleme (öğrenci no / ad soyad / sınıf / ders kodu vb. farklı yazımlar)
# - ogrenci_no için UNIQUE constraint'i otomatik garanti eder
# - ders_kodu normalizasyonu: blm-303, BLM 303, blm303 -> "blm303"
# - Şema adları tam nitelikli: bilgisayar.ogrenci, bilgisayar.ders, bilgisayar.ogrenci_ders
# - UPSERT (ON CONFLICT) ile öğrenci güncelleme, ogrenci_ders tekrarı engelleme
# - Ayrıntılı hata günlüğü ve özet
# - (İsteğe bağlı) bölüm bazlı önce sil-yükle modu
#
# Gerekli paketler:
#   pip install psycopg2-binary PySide6 pandas openpyxl

import re
import sys
import traceback
import psycopg2
import pandas as pd

from psycopg2.extras import execute_batch
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog,
    QMessageBox, QTableWidget, QTableWidgetItem, QHBoxLayout, QCheckBox
)
from PySide6.QtGui import QFont


# ---------- VERITABANI ----------

def get_db_connection():
    # Gerekirse burayı kendi ortamina göre güncelle
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432",
        application_name="OgrenciYukleyici"
    )


SCHEMA = "bilgisayar"


def ensure_unique_constraint_ogrenci_no(conn):
    """ogrenci_no sütununda UNIQUE yoksa oluşturur."""
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT 1
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = %s
              AND t.relname = 'ogrenci'
              AND c.contype = 'u'
              AND c.conname = 'ogrenci_no_unique';
        """, (SCHEMA,))
        exists = cur.fetchone() is not None

        if not exists:
            # Aynı isimli index/constraint yoksa ekle
            # Not: IF NOT EXISTS doğrudan constraint için yok; katalogdan kontrol ettik.
            cur.execute(f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint c
                        JOIN pg_class t ON t.oid = c.conrelid
                        JOIN pg_namespace n ON n.oid = t.relnamespace
                        WHERE n.nspname = %s
                          AND t.relname = 'ogrenci'
                          AND c.contype = 'u'
                          AND c.conname = 'ogrenci_no_unique'
                    ) THEN
                        ALTER TABLE {SCHEMA}.ogrenci
                        ADD CONSTRAINT ogrenci_no_unique UNIQUE (ogrenci_no);
                    END IF;
                END$$;
            """, (SCHEMA,))


def ensure_foreign_keys(conn):
    """ogrenci_ders için doğru FK'lar yoksa oluşturur (CASCADE)."""
    with conn.cursor() as cur:
        # ogrenci_id FK
        cur.execute(f"""
            SELECT 1
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = %s
              AND t.relname = 'ogrenci_ders'
              AND c.conname = 'ogrenci_ders_ogrenci_id_fkey';
        """, (SCHEMA,))
        if cur.fetchone() is None:
            cur.execute(f"""
                ALTER TABLE {SCHEMA}.ogrenci_ders
                ADD CONSTRAINT ogrenci_ders_ogrenci_id_fkey
                FOREIGN KEY (ogrenci_id) REFERENCES {SCHEMA}.ogrenci(ogrenci_id)
                ON DELETE CASCADE ON UPDATE CASCADE;
            """)

        # ders_id FK
        cur.execute(f"""
            SELECT 1
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = %s
              AND t.relname = 'ogrenci_ders'
              AND c.conname = 'ogrenci_ders_ders_id_fkey';
        """, (SCHEMA,))
        if cur.fetchone() is None:
            cur.execute(f"""
                ALTER TABLE {SCHEMA}.ogrenci_ders
                ADD CONSTRAINT ogrenci_ders_ders_id_fkey
                FOREIGN KEY (ders_id) REFERENCES {SCHEMA}.ders(ders_id)
                ON DELETE CASCADE ON UPDATE CASCADE;
            """)


def normalize_ders_kodu(s: str) -> str:
    """Ders kodunu karşılaştırma için normalize eder: 'BLM-303 ' -> 'blm303'."""
    s = (s or "").strip()
    # A-Z / a-z / 0-9 dışını sil, tolower
    return re.sub(r"[^A-Za-z0-9]", "", s).lower()


def flexible_column(df: pd.DataFrame, names):
    """names: olası başlık varyasyonları listesi; df.columns (lower) içinde ilk eşleşeni döndür."""
    for n in names:
        if n in df.columns:
            return n
    return None


# ---------- UI ----------

class OgrenciYuklePenceresi(QWidget):
    def __init__(self, bolum_id: int, rol="koordinator"):
        super().__init__()
        self.bolum_id = bolum_id
        self.rol = rol
        self.df: pd.DataFrame | None = None

        self.setWindowTitle("👩‍🎓 Öğrenci Listesi Yükle")
        self.setGeometry(250, 180, 900, 560)

        root = QVBoxLayout()

        baslik = QLabel("👩‍🎓 Excel'den Öğrenci Listesi Yükleme")
        baslik.setFont(QFont("Arial", 16, QFont.Bold))
        root.addWidget(baslik)

        aciklama = QLabel(
            "Excel sütunları otomatik tanınır (büyük/küçük harf fark etmez).\n"
            "Beklenen sütunlar:\n"
            " • Öğrenci No  • Ad Soyad  • Sınıf  • Ders Kodu (veya Ders)\n"
            "Not: Aynı öğrencinin birden çok dersi tekil satırlarda olabilir."
        )
        aciklama.setWordWrap(True)
        root.addWidget(aciklama)

        topbar = QHBoxLayout()
        self.btn_dosya = QPushButton("📂 Excel Dosyası Seç")
        self.btn_dosya.clicked.connect(self.dosya_sec)
        topbar.addWidget(self.btn_dosya)

        self.chk_once_sil = QCheckBox(
            "Bu bölüme ait eski öğrenci ve ilişkileri temizle (önerilir)")
        self.chk_once_sil.setChecked(True)
        topbar.addWidget(self.chk_once_sil)

        root.addLayout(topbar)

        self.tablo = QTableWidget()
        root.addWidget(self.tablo)

        self.btn_kaydet = QPushButton("💾 Veritabanına Kaydet")
        self.btn_kaydet.clicked.connect(self.veritabani_kaydet)
        root.addWidget(self.btn_kaydet)

        self.setLayout(root)
        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # --- EXCEL YÜKLE ---

    def dosya_sec(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Excel Dosyası Seç", "", "Excel Dosyaları (*.xlsx *.xls)"
        )
        if not path:
            return

        try:
            df = pd.read_excel(path)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Excel okunamadı:\n{e}")
            return

        df = df.fillna("")
        df.columns = [str(c).strip().lower() for c in df.columns]

        # Esnek sütun eşleme
        col_ogrno = flexible_column(df, [
            "öğrenci no", "ogrenci no", "ogrenci_no", "ogrencino", "no", "ogr no", "ogrenci-numarasi", "ogrenci numarasi"
        ])
        col_adsoyad = flexible_column(df, [
            "ad soyad", "adi soyadi", "adsoyad", "isim", "öğrenci adı soyadı", "ogrenci adi soyadi", "ogrenci adi", "ogrenci soyadi"
        ])
        col_sinif = flexible_column(df, [
            "sınıf", "sinif", "sınıfı", "ogrenci sinifi", "ogrenci sınıfı", "class"
        ])
        col_derskodu = flexible_column(df, [
            "ders kodu", "derskodu", "ders", "kod", "ders kod", "ders_kodu", "ders-kodu"
        ])

        missing = []
        if not col_ogrno:
            missing.append("Öğrenci No")
        if not col_adsoyad:
            missing.append("Ad Soyad")
        if not col_sinif:
            missing.append("Sınıf")
        if not col_derskodu:
            missing.append("Ders Kodu (veya Ders)")

        if missing:
            QMessageBox.warning(self, "Uyarı",
                                "Excel formatı hatalı!\nEksik başlıklar: " + ", ".join(missing))
            return

        # Standart kolon isimlerine indir
        df_std = pd.DataFrame({
            "ogrenci_no": df[col_ogrno].astype(str).str.strip(),
            "ad_soyad": df[col_adsoyad].astype(str).str.strip(),
            "sinif_raw": df[col_sinif].astype(str).str.strip(),
            "ders_kodu_raw": df[col_derskodu].astype(str).str.strip(),
        })

        # Boş satırları ele
        df_std = df_std[(df_std["ogrenci_no"] != "") &
                        (df_std["ders_kodu_raw"] != "")]
        df_std.reset_index(drop=True, inplace=True)

        self.df = df_std

        # Önizleme
        self.tablo.setRowCount(len(self.df))
        self.tablo.setColumnCount(len(self.df.columns))
        self.tablo.setHorizontalHeaderLabels(list(self.df.columns))
        for i in range(len(self.df)):
            for j, col in enumerate(self.df.columns):
                self.tablo.setItem(
                    i, j, QTableWidgetItem(str(self.df.iloc[i, j])))

        QMessageBox.information(
            self, "Tamam", f"Excel yüklendi. Satır sayısı: {len(self.df)}")

    # --- KAYDET ---
    def veritabani_kaydet(self):
        if self.df is None or self.df.empty:
            QMessageBox.warning(
                self, "Uyarı", "Önce geçerli bir Excel yükleyin!")
            return

        # sinif sayıya indir
        df = self.df.copy()
        df["sinif"] = df["sinif_raw"].apply(lambda s: int(
            re.search(r"\d+", s).group()) if re.search(r"\d+", s) else None)
        df["ders_kodu_norm"] = df["ders_kodu_raw"].apply(normalize_ders_kodu)

        # toplu iş: transaction
        conn = None
        try:
            conn = get_db_connection()
            conn.autocommit = False

            ensure_unique_constraint_ogrenci_no(conn)
            ensure_foreign_keys(conn)

            with conn.cursor() as cur:
                if self.chk_once_sil.isChecked():
                    # Bu bölüme ait öğrencilerin ogrenci_ders kayıtlarını ve öğrencileri sil
                    cur.execute(f"""
                        DELETE FROM {SCHEMA}.ogrenci_ders
                        WHERE ogrenci_id IN (
                            SELECT ogrenci_id FROM {SCHEMA}.ogrenci WHERE bolum_id = %s
                        );
                    """, (self.bolum_id,))
                    cur.execute(
                        f"DELETE FROM {SCHEMA}.ogrenci WHERE bolum_id = %s;", (self.bolum_id,))

                # 1) Ogrencileri UPSERT
                # Not: execute_batch ile hızlanır
                upsert_sql = f"""
                    INSERT INTO {SCHEMA}.ogrenci (ogrenci_no, ad_soyad, sinif, bolum_id)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (ogrenci_no) DO UPDATE
                    SET ad_soyad = EXCLUDED.ad_soyad,
                        sinif = EXCLUDED.sinif,
                        bolum_id = EXCLUDED.bolum_id;
                """
                ogr_values = []
                for _, r in df.iterrows():
                    ogr_values.append((
                        r["ogrenci_no"], r["ad_soyad"], r["sinif"], self.bolum_id
                    ))
                execute_batch(cur, upsert_sql, ogr_values, page_size=100)

                # 2) Ders kodundan ders_id haritası
                #   Tek seferde ders tablosunu çekip normalize ederek map kuruyoruz
                cur.execute(f"""
                    SELECT ders_id, LOWER(REPLACE(TRIM(ders_kodu), '-', '')) AS ders_kodu_key
                    FROM {SCHEMA}.ders
                    WHERE bolum_id = %s OR %s IS NULL
                """, (self.bolum_id, None))
                ders_rows = cur.fetchall()
                ders_map = {}  # key -> ders_id
                for ders_id, key in ders_rows:
                    if key:
                        ders_map[key] = ders_id

                # 3) ogrenci_no -> ogrenci_id haritası
                cur.execute(f"""
                    SELECT ogrenci_id, ogrenci_no
                    FROM {SCHEMA}.ogrenci
                    WHERE bolum_id = %s;
                """, (self.bolum_id,))
                ogr_rows = cur.fetchall()
                ogr_map = {no: oid for (oid, no) in ogr_rows}

                # 4) ogrenci_ders ekleme (ON CONFLICT DO NOTHING için unique index gerekir)
                #    Bu tabloya natural unique (ogrenci_id, ders_id) koyalım (yoksa).
                cur.execute(f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_class i
                            JOIN pg_namespace n ON n.oid = i.relnamespace
                            WHERE n.nspname = %s AND i.relname = 'uq_ogrenci_ders_ogr_ders'
                        ) THEN
                            CREATE UNIQUE INDEX uq_ogrenci_ders_ogr_ders
                            ON {SCHEMA}.ogrenci_ders (ogrenci_id, ders_id);
                        END IF;
                    END$$;
                """, (SCHEMA,))

                insert_rel_sql = f"""
                    INSERT INTO {SCHEMA}.ogrenci_ders (ogrenci_id, ders_id)
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING;
                """

                rel_values = []
                hatalar = []  # (satir_no, sebep)
                for idx, r in df.iterrows():
                    no = r["ogrenci_no"]
                    key = r["ders_kodu_norm"]

                    if not no or not key:
                        # zaten boşlar filtrelendi ama yine de
                        continue

                    ogr_id = ogr_map.get(no)
                    ders_id = ders_map.get(key)

                    if ogr_id is None:
                        hatalar.append(
                            (idx + 2, f"Öğrenci bulunamadı (no={no})"))
                        continue
                    if ders_id is None:
                        hatalar.append(
                            (idx + 2, f"Ders bulunamadı (kod={r['ders_kodu_raw']})"))
                        continue

                    rel_values.append((ogr_id, ders_id))

                if rel_values:
                    execute_batch(cur, insert_rel_sql,
                                  rel_values, page_size=200)

            conn.commit()

            # Özet
            if len(hatalar) == 0:
                QMessageBox.information(
                    self, "Başarılı", "✅ Tüm öğrenciler ve ders ilişkileri başarıyla kaydedildi!")
            else:
                # İlk 15 hatayı göster
                shown = "\n".join(
                    [f"Satır {s}: {why}" for s, why in hatalar[:15]])
                extra = "" if len(
                    hatalar) <= 15 else f"\n(+{len(hatalar)-15} benzer hata daha)"
                QMessageBox.warning(
                    self,
                    "Kısmi Hata",
                    f"[UYARI] Bazı kayıtlar atlandı: {len(hatalar)}\n\n{shown}{extra}"
                )

        except Exception as e:
            if conn:
                conn.rollback()
            tb = traceback.format_exc(limit=3)
            QMessageBox.critical(
                self, "Hata", f"Veri kaydı sırasında hata oluştu:\n{e}\n\n{tb}")
        finally:
            if conn:
                conn.close()


# ---- Tek başına çalıştırma için basit demo ----
if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Ör: Bilgisayar Müh. bolum_id=1
    w = OgrenciYuklePenceresi(bolum_id=1, rol="koordinator")
    w.show()
    sys.exit(app.exec())
