# -*- coding: utf-8 -*-
import psycopg2
from PySide6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout,
    QListWidget, QLabel, QMessageBox, QListWidgetItem
)
from PySide6.QtGui import QFont
from PySide6.QtCore import Qt


# ------------------ Veritabanı bağlantısı ------------------
def get_db_connection():
    return psycopg2.connect(
        dbname="sinav_takvimi",
        user="postgres",
        password="1315",
        host="localhost",
        port="5432"
    )


# ------------------ DERS LİSTESİ PENCERESİ ------------------
class DersListesiPenceresi(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("📚 Ders Listesi Menüsü")
        self.setGeometry(300, 200, 850, 500)

        ana = QHBoxLayout(self)

        # Sol panel: Dersler
        sol = QVBoxLayout()
        lbl_sol = QLabel("📘 Dersler")
        lbl_sol.setFont(QFont("Arial", 12, QFont.Bold))
        self.ders_listesi = QListWidget()
        self.ders_listesi.setFont(QFont("Arial", 10))
        self.ders_listesi.itemClicked.connect(self.ders_secildi)
        sol.addWidget(lbl_sol)
        sol.addWidget(self.ders_listesi)

        # Sağ panel: Öğrenciler
        sag = QVBoxLayout()
        lbl_sag = QLabel("👩‍🎓 Bu Dersi Alan Öğrenciler")
        lbl_sag.setFont(QFont("Arial", 12, QFont.Bold))
        self.ogrenci_listesi = QListWidget()
        self.ogrenci_listesi.setFont(QFont("Arial", 10))
        sag.addWidget(lbl_sag)
        sag.addWidget(self.ogrenci_listesi)

        ana.addLayout(sol, 2)
        ana.addLayout(sag, 3)

        # Başlangıçta dersleri yükle
        self.dersleri_yukle()

    # ------------------ Dersleri Listele ------------------
    def dersleri_yukle(self):
        conn = None
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")
            # 🔹 Artık hoca_adi ve ders_turu da getiriliyor
            cur.execute("""
                SELECT ders_id, ders_kodu, ders_adi, COALESCE(hoca_adi, '-'), COALESCE(ders_turu, 'Zorunlu')
                FROM ders
                ORDER BY ders_kodu;
            """)
            veriler = cur.fetchall()

            self.ders_listesi.clear()
            if not veriler:
                self.ders_listesi.addItem(
                    "⚠️ Veritabanında hiç ders bulunamadı.")
                return

            for ders_id, kod, ad, hoca, tur in veriler:
                # 🧩 Görsel olarak zengin liste öğesi
                metin = f"{kod} – {ad}\n👨‍🏫 {hoca} | Tür: {tur}"
                item = QListWidgetItem(metin)
                item.setData(Qt.UserRole, int(ders_id))
                self.ders_listesi.addItem(item)

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Dersler yüklenemedi:\n{e}")
        finally:
            if conn:
                conn.close()

    # ------------------ Dersi Seçince Öğrencileri Göster ------------------
    def ders_secildi(self, item):
        ders_id = item.data(Qt.UserRole)
        if ders_id is None:
            self.ogrenci_listesi.clear()
            self.ogrenci_listesi.addItem("⚠️ Ders ID okunamadı.")
            return

        conn = None
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            cur.execute("""
                SELECT o.ogrenci_no, o.ad_soyad
                FROM ogrenci o
                JOIN ogrenci_ders od ON o.ogrenci_id = od.ogrenci_id
                WHERE od.ders_id = %s
                ORDER BY o.ogrenci_no;
            """, (ders_id,))
            ogr = cur.fetchall()

            self.ogrenci_listesi.clear()
            if not ogr:
                self.ogrenci_listesi.addItem(
                    "📭 Bu dersi alan öğrenci bulunamadı.")
            else:
                for no, ad in ogr:
                    self.ogrenci_listesi.addItem(f"{no} – {ad}")

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Öğrenciler yüklenemedi:\n{e}")
        finally:
            if conn:
                conn.close()


# ------------------ Test Amaçlı ------------------
if __name__ == "__main__":
    app = QApplication([])
    pencere = DersListesiPenceresi()
    pencere.show()
    app.exec()
