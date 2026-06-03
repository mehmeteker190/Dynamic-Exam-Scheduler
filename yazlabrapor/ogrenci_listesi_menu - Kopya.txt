# -*- coding: utf-8 -*-
import psycopg2
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPushButton, QLabel, QListWidget, QMessageBox
)
from PySide6.QtGui import QFont


# ------------------ 🔌 Veritabanı Bağlantısı ------------------
def get_db_connection():
    """
    PostgreSQL bağlantısını kurar ve döndürür.
    Bağlantı kurulamazsa None döner.
    """
    try:
        conn = psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432",
            connect_timeout=10
        )
        return conn
    except Exception as e:
        QMessageBox.critical(None, "Bağlantı Hatası",
                             f"Veritabanına bağlanılamadı:\n{e}")
        return None


# ------------------ 🗂️ ÖĞRENCİ LİSTESİ MENÜSÜ ------------------
class OgrenciListesiPenceresi(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🗂️ Öğrenci Listesi Menüsü")
        self.setGeometry(400, 200, 650, 480)
        self.setFont(QFont("Segoe UI", 10))

        ana_layout = QVBoxLayout(self)

        # 🔹 Arama Alanı
        arama_layout = QHBoxLayout()
        self.arama_input = QLineEdit()
        self.arama_input.setPlaceholderText("Öğrenci Numarasını Girin...")
        self.arama_input.setFont(QFont("Segoe UI", 11))

        self.ara_buton = QPushButton("🔍 Ara")
        self.ara_buton.clicked.connect(self.ogrenci_ara)

        arama_layout.addWidget(self.arama_input)
        arama_layout.addWidget(self.ara_buton)
        ana_layout.addLayout(arama_layout)

        # 🔹 Öğrenci Bilgisi
        self.ogrenci_label = QLabel("Öğrenci: -")
        self.ogrenci_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        ana_layout.addWidget(self.ogrenci_label)

        # 🔹 Ders Listesi
        self.ders_listesi = QListWidget()
        self.ders_listesi.setFont(QFont("Segoe UI", 10))
        ana_layout.addWidget(self.ders_listesi)

        # 🔹 Alt Butonlar
        alt_layout = QHBoxLayout()

        self.tum_buton = QPushButton("🧾 Tüm Öğrencileri Listele")
        self.tum_buton.clicked.connect(self.tum_ogrencileri_listele)

        self.temizle_buton = QPushButton("🗑️ Temizle")
        self.temizle_buton.clicked.connect(self.temizle)

        self.kapat_buton = QPushButton("🚪 Kapat")
        self.kapat_buton.clicked.connect(self.close)

        alt_layout.addWidget(self.tum_buton)
        alt_layout.addWidget(self.temizle_buton)
        alt_layout.addWidget(self.kapat_buton)
        ana_layout.addLayout(alt_layout)

        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    # ------------------ 🔍 Öğrenci Arama ------------------

    def ogrenci_ara(self):
        ogr_no = self.arama_input.text().strip()
        if not ogr_no:
            QMessageBox.warning(
                self, "Uyarı", "Lütfen bir öğrenci numarası giriniz!")
            return

        conn = get_db_connection()
        if not conn:
            return

        try:
            cur = conn.cursor()

            # Şemayı açıkça belirt — her sorguda güvenli
            cur.execute("""
                SELECT ad_soyad, ogrenci_id 
                FROM bilgisayar.ogrenci 
                WHERE ogrenci_no = %s;
            """, (ogr_no,))
            row = cur.fetchone()

            self.ders_listesi.clear()

            if not row:
                self.ogrenci_label.setText("Öğrenci: -")
                QMessageBox.information(
                    self, "Sonuç", "Bu numaraya ait öğrenci bulunamadı!")
                return

            ad_soyad, ogrenci_id = row
            self.ogrenci_label.setText(f"Öğrenci: {ad_soyad}")

            # 🔹 Bu öğrencinin aldığı dersleri getir
            cur.execute("""
                SELECT d.ders_adi, d.ders_kodu
                FROM bilgisayar.ogrenci_ders od
                JOIN bilgisayar.ders d ON od.ders_id = d.ders_id
                WHERE od.ogrenci_id = %s
                ORDER BY d.ders_kodu;
            """, (ogrenci_id,))

            dersler = cur.fetchall()

            if not dersler:
                self.ders_listesi.addItem(
                    "📭 Bu öğrencinin kayıtlı dersi bulunamadı.")
            else:
                for ders_adi, ders_kodu in dersler:
                    self.ders_listesi.addItem(
                        f"{ders_adi} (Kodu: {ders_kodu})")

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası:\n{e}")
        finally:
            if conn:
                conn.close()

    # ------------------ 🧾 Tüm Öğrencileri Listele ------------------
    def tum_ogrencileri_listele(self):
        conn = get_db_connection()
        if not conn:
            return

        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT ogrenci_no, ad_soyad
                FROM bilgisayar.ogrenci
                ORDER BY ogrenci_no;
            """)
            rows = cur.fetchall()

            self.ders_listesi.clear()
            self.ogrenci_label.setText("Tüm Öğrenciler:")

            if not rows:
                self.ders_listesi.addItem("⚠️ Henüz öğrenci kaydı bulunmuyor.")
            else:
                for ogr_no, ad in rows:
                    self.ders_listesi.addItem(f"{ogr_no} - {ad}")

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası:\n{e}")
        finally:
            conn.close()

    # ------------------ 🗑️ Temizle ------------------
    def temizle(self):
        self.arama_input.clear()
        self.ders_listesi.clear()
        self.ogrenci_label.setText("Öğrenci: -")


# ------------------ 🧪 Test Amaçlı Çalıştırma ------------------
if __name__ == "__main__":
    app = QApplication([])
    win = OgrenciListesiPenceresi()
    win.show()
    app.exec()
