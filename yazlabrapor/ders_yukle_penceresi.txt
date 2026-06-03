# -*- coding: utf-8 -*-
# Ders Listesi Yükleme Penceresi — sağlam sürüm
# (Bilgisayar Müh. için YAZLAB-1 Proje 1)
#
# Gerekli paketler:
#   pip install PySide6 psycopg2-binary pandas openpyxl

import re
import sys
import traceback
import psycopg2
import pandas as pd
from psycopg2.extras import execute_batch
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem,
    QCheckBox, QHBoxLayout
)
from PySide6.QtGui import QFont

SCHEMA = "bilgisayar"


def get_db_connection():
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432"
    )


def normalize_ders_kodu(s: str) -> str:
    s = (s or "").strip()
    return re.sub(r"[^A-Za-z0-9]", "", s).lower()


def flexible_column(df: pd.DataFrame, names):
    for n in names:
        if n in df.columns:
            return n
    return None


class DersYuklePenceresi(QWidget):
    def __init__(self, bolum_id, rol="koordinator"):
        super().__init__()
        self.bolum_id = bolum_id
        self.rol = rol
        self.df = None

        self.setWindowTitle("📘 Ders Listesi Yükle")
        self.setGeometry(250, 180, 900, 560)

        root = QVBoxLayout()

        baslik = QLabel("📘 Excel'den Ders Listesi Yükleme")
        baslik.setFont(QFont("Arial", 16, QFont.Bold))
        root.addWidget(baslik)

        aciklama = QLabel(
            "Excel sütunları otomatik tanınır (büyük/küçük harf fark etmez).\n"
            "Beklenen sütunlar:\n"
            " • Ders Kodu • Ders Adı • Sınıf • Dönem (isteğe bağlı)\n"
            " • Hoca Adı • Ders Türü (Zorunlu/Seçmeli)"
        )
        aciklama.setWordWrap(True)
        root.addWidget(aciklama)

        topbar = QHBoxLayout()
        self.btn_dosya = QPushButton("📂 Excel Dosyası Seç")
        self.btn_dosya.clicked.connect(self.dosya_sec)
        topbar.addWidget(self.btn_dosya)

        self.chk_once_sil = QCheckBox(
            "Bu bölüme ait eski ders kayıtlarını temizle")
        self.chk_once_sil.setChecked(True)
        topbar.addWidget(self.chk_once_sil)
        root.addLayout(topbar)

        self.tablo = QTableWidget()
        root.addWidget(self.tablo)

        self.btn_kaydet = QPushButton("💾 Veritabanına Kaydet")
        self.btn_kaydet.clicked.connect(self.veritabani_kaydet)
        root.addWidget(self.btn_kaydet)

        self.setLayout(root)

    # -------- Excel seçme --------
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

        df.fillna("", inplace=True)
        df.columns = [str(c).strip().lower() for c in df.columns]

        col_kod = flexible_column(
            df, ["ders kodu", "derskodu", "kod", "ders kod", "ders_kodu", "ders-kodu"])
        col_ad = flexible_column(
            df, ["ders adı", "ders adi", "ders", "ders ismi", "adi", "isim"])
        col_sinif = flexible_column(df, ["sınıf", "sinif", "sınıfı"])
        col_donem = flexible_column(
            df, ["dönem", "donem", "yarıyıl", "yariyil"])
        col_hoca = flexible_column(
            df, ["hoca", "öğretim üyesi", "ogretim uyesi", "öğretmen", "hoca adı", "hoca adi"])
        col_tur = flexible_column(
            df, ["ders türü", "tur", "tür", "zorunlu/seçmeli", "zorunluluk", "ders tür"])

        missing = []
        if not col_kod:
            missing.append("Ders Kodu")
        if not col_ad:
            missing.append("Ders Adı")
        if not col_sinif:
            missing.append("Sınıf")
        if not col_hoca:
            missing.append("Hoca Adı")
        if not col_tur:
            missing.append("Ders Türü")
        if missing:
            QMessageBox.warning(
                self, "Uyarı", f"Excel formatı hatalı!\nEksik başlıklar: {', '.join(missing)}")
            return

        df_std = pd.DataFrame({
            "ders_kodu": df[col_kod].astype(str).str.strip(),
            "ders_adi": df[col_ad].astype(str).str.strip(),
            "sinif_raw": df[col_sinif].astype(str).str.strip(),
            "donem_raw": df[col_donem].astype(str).str.strip() if col_donem else "",
            "hoca_adi": df[col_hoca].astype(str).str.strip(),
            "ders_turu": df[col_tur].astype(str).str.strip(),
        })

        df_std = df_std[df_std["ders_kodu"] != ""]
        df_std.reset_index(drop=True, inplace=True)
        self.df = df_std

        self.tablo.setRowCount(len(self.df))
        self.tablo.setColumnCount(len(self.df.columns))
        self.tablo.setHorizontalHeaderLabels(self.df.columns)
        for i in range(len(self.df)):
            for j, col in enumerate(self.df.columns):
                self.tablo.setItem(
                    i, j, QTableWidgetItem(str(self.df.iloc[i, j])))

        QMessageBox.information(
            self, "Tamam", f"Excel yüklendi ({len(self.df)} satır).")

    # -------- Kaydetme --------
    def veritabani_kaydet(self):
        if self.df is None or self.df.empty:
            QMessageBox.warning(
                self, "Uyarı", "Önce geçerli bir Excel yükleyin!")
            return

        conn = None
        try:
            conn = get_db_connection()
            conn.autocommit = False
            cur = conn.cursor()

            # UNIQUE constraint kontrolü
            cur.execute(f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint c
                        JOIN pg_class t ON t.oid = c.conrelid
                        JOIN pg_namespace n ON n.oid = t.relnamespace
                        WHERE n.nspname = '{SCHEMA}' AND t.relname = 'ders' AND c.conname = 'ders_kodu_unique'
                    ) THEN
                        ALTER TABLE {SCHEMA}.ders
                        ADD CONSTRAINT ders_kodu_unique UNIQUE (ders_kodu);
                    END IF;
                END$$;
            """)

            if self.chk_once_sil.isChecked():
                cur.execute(
                    f"DELETE FROM {SCHEMA}.ders WHERE bolum_id = %s;", (self.bolum_id,))

            upsert_sql = f"""
                INSERT INTO {SCHEMA}.ders (ders_kodu, ders_adi, sinif, donem, bolum_id, hoca_adi, ders_turu)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (ders_kodu) DO UPDATE
                SET ders_adi = EXCLUDED.ders_adi,
                    sinif = EXCLUDED.sinif,
                    donem = EXCLUDED.donem,
                    bolum_id = EXCLUDED.bolum_id,
                    hoca_adi = EXCLUDED.hoca_adi,
                    ders_turu = EXCLUDED.ders_turu;
            """

            ders_values, hatalar = [], []

            for idx, r in self.df.iterrows():
                kod = r["ders_kodu"]
                ders_kodu_norm = normalize_ders_kodu(kod)
                if not kod:
                    hatalar.append(f"Satır {idx+2}: Boş ders kodu")
                    continue
                sinif_match = re.search(r"\d+", str(r["sinif_raw"]))
                sinif = int(sinif_match.group()) if sinif_match else None
                donem_match = re.search(r"\d+", str(r["donem_raw"]))
                donem = int(donem_match.group()) if donem_match else None

                ders_values.append((
                    kod.strip(),
                    r["ders_adi"],
                    sinif,
                    donem,
                    self.bolum_id,
                    r["hoca_adi"],
                    r["ders_turu"]
                ))

            if ders_values:
                execute_batch(cur, upsert_sql, ders_values, page_size=100)

            conn.commit()
            if hatalar:
                shown = "\n".join(hatalar[:10])
                extra = "" if len(
                    hatalar) <= 10 else f"\n(+{len(hatalar)-10} benzer hata daha)"
                QMessageBox.warning(self, "Kısmi Hata",
                                    f"Bazı satırlar atlandı ({len(hatalar)}):\n{shown}{extra}")
            else:
                QMessageBox.information(
                    self, "Başarılı", "✅ Tüm dersler başarıyla kaydedildi!")

        except Exception as e:
            if conn:
                conn.rollback()
            tb = traceback.format_exc(limit=3)
            QMessageBox.critical(self, "Hata", f"Hata oluştu:\n{e}\n\n{tb}")
        finally:
            if conn:
                conn.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = DersYuklePenceresi(bolum_id=1)
    w.show()
    sys.exit(app.exec())
