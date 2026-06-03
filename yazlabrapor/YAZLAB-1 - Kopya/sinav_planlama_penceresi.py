# -*- coding: utf-8 -*-
import psycopg2
import pandas as pd
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QMessageBox, QHBoxLayout,
)
from PySide6.QtGui import QFont
from PySide6.QtCore import QDate
from sinav_planlama_algoritmasi import SinavPlanlayici


# ------------------ Veritabanı bağlantısı ------------------
def get_db_connection():
    try:
        return psycopg2.connect(
            dbname="sinav_takvimi",
            user="postgres",
            password="1315",
            host="localhost",
            port="5432"
        )
    except Exception as e:
        print("[HATA] Veritabanı bağlantısı başarısız:", e)
        return None


# =============================== SINAV PLANLAMA ===============================
class SinavPlanlamaPenceresi(QWidget):
    """
    KısıtlarPenceresi’nden gelen verilerle sınav programını otomatik oluşturur.
    Özellikler:
      - Tarih/gün kısıtlarını uygular
      - Öğrenci çakışmalarını engeller
      - Kapasite kontrolü yapar
      - Excel çıktısı oluşturur
      - Sınav planını veritabanına kaydeder
    """

    def __init__(self, kisit_verileri):
        super().__init__()
        self.kisitlar = kisit_verileri
        self.setWindowTitle("📅 Sınav Planlama")
        self.setGeometry(250, 250, 950, 600)

        self.dersler = kisit_verileri.get("dersler", [])
        self.baslangic = QDate.fromString(
            kisit_verileri.get("baslangic"), "yyyy-MM-dd")
        self.bitis = QDate.fromString(
            kisit_verileri.get("bitis"), "yyyy-MM-dd")
        self.kapali_gunler = kisit_verileri.get("kapali_gunler", [])
        self.sinav_turu = kisit_verileri.get("sinav_turu", "Vize")
        # 🔹 Varsayılan sınav süresi (dk)
        # Eğer kısıtlar penceresinden süre bilgisi geldiyse onu al, yoksa 75 dk
        self.sure = self.kisitlar.get(
            "sure", 75) if hasattr(self, "kisitlar") else 75
        print(f"[INIT] Varsayılan sınav süresi: {self.sure} dk")

        # ---------------- UI ----------------
        ana = QVBoxLayout()
        baslik = QLabel(f"📅 {self.sinav_turu} Sınav Programı")
        baslik.setFont(QFont("Arial", 14, QFont.Bold))
        ana.addWidget(baslik)

        # --- Butonlar ---
        h_btn = QHBoxLayout()
        self.btn_otomatik = QPushButton("⚙️ Otomatik Program Oluştur")
        self.btn_excel = QPushButton("📤 Excel’e Aktar")
        self.btn_kaydet = QPushButton("💾 Sınav Programını Kaydet")
        self.btn_kaydet.setEnabled(False)  # Başta pasif

        h_btn.addWidget(self.btn_otomatik)
        h_btn.addWidget(self.btn_excel)
        h_btn.addWidget(self.btn_kaydet)
        ana.addLayout(h_btn)

        # --- Tablo ---
        self.tablo = QTableWidget()
        self.tablo.setColumnCount(5)
        self.tablo.setHorizontalHeaderLabels(
            ["Tarih", "Saat", "Ders Adı", "Derslik", "Süre (dk)"])
        # Süreyi elle değiştirilebilir yap
        self.tablo.setEditTriggers(QTableWidget.AllEditTriggers)
        ana.addWidget(self.tablo)
        self.setLayout(ana)

        # --- Bağlantılar ---
        self.btn_otomatik.clicked.connect(self.otomatik_planla)
        self.btn_kaydet.clicked.connect(self.plan_kaydet)

        self.plan = []  # plan verilerini saklayacağız

        # 🌙 Ortak stil yükle
        with open("style.qss", "r") as f:
            self.setStyleSheet(f.read())

    def otomatik_planla(self):
        print("[TRACE] otomatik_planla() çağrıldı")

        """Her derslik için ayrı sınav kaydı oluşturur (tam senkronize sürüm)."""
        try:
            print("\n[DEBUG] --- otomatik_planla başladı ---")

            # 1️⃣ Planlayıcıyı başlat
            from sinav_planlama_algoritmasi import SinavPlanlayici
            print("[DEBUG] SinavPlanlayici başlatılıyor...")
            planlayici = SinavPlanlayici(self.kisitlar)
            planlayici.planla()
            plan, hatalar = planlayici.get_plan()
            print(
                f"[DEBUG] Toplam plan kaydı: {len(plan)}, Hata sayısı: {len(hatalar)}")

            # 2️⃣ Hataları kontrol et
            if hatalar:
                print("[HATA] Kısıt hataları:", hatalar)
                QMessageBox.critical(self, "Kısıt Hatası", "\n".join(hatalar))
                return

            # 3️⃣ Planı tabloya yazdır
            self.tablo.setRowCount(len(plan))
            for i, (tarih, saat, ders_adi, derslik_adi) in enumerate(plan):
                self.tablo.setItem(i, 0, QTableWidgetItem(str(tarih)))
                self.tablo.setItem(i, 1, QTableWidgetItem(str(saat)))
                self.tablo.setItem(i, 2, QTableWidgetItem(ders_adi))
                self.tablo.setItem(i, 3, QTableWidgetItem(derslik_adi))
                self.tablo.setItem(i, 4, QTableWidgetItem(str(self.sure)))
            print("[DEBUG] Tablo dolduruldu.")

            # 4️⃣ Veritabanı bağlantısını aç
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 5️⃣ Önce eski sınav ve atamaları temizle
            cur.execute("DELETE FROM sinav_derslik;")
            cur.execute("DELETE FROM sinav;")
            conn.commit()
            print("[OK] Eski sınav ve derslik kayıtları temizlendi.")

            # 6️⃣ Tüm derslikleri kapasiteye göre sırala
            cur.execute("""
                SELECT derslik_id, derslik_adi, kapasite
                FROM derslik
                WHERE kapasite > 0
                ORDER BY kapasite DESC;
            """)
            derslikler = cur.fetchall()
            print(
                f"[DEBUG] {len(derslikler)} derslik bulundu (kapasiteye göre sıralı).")

            # 7️⃣ Plan verilerini kaydet (her derslik için ayrı sınav_id)
            # Her ders sadece 1 kez işlensin (plan listesinde tekrarlananlar elenir)
            unique_dersler = {}
            for tarih, saat, ders_adi, _ in plan:
                if ders_adi not in unique_dersler:
                    unique_dersler[ders_adi] = (tarih, saat)

            for ders_adi, (tarih, saat) in unique_dersler.items():
                print(f"\n[DEBUG] Ders işleniyor: {ders_adi} ({tarih} {saat})")

                # Ders_id'yi bul
                cur.execute(
                    "SELECT ders_id FROM ders WHERE ders_adi = %s;", (ders_adi,))
                row = cur.fetchone()
                if not row:
                    print(f"[UYARI] Ders bulunamadı: {ders_adi}")
                    continue
                ders_id = row[0]

                # Öğrenci sayısını al
                cur.execute("""
                    SELECT COUNT(*) 
                    FROM ogrenci_ders od 
                    WHERE od.ders_id = %s;
                """, (ders_id,))
                ogrenci_sayisi = cur.fetchone()[0]
                print(
                    f"[DEBUG] {ders_adi} dersinde {ogrenci_sayisi} öğrenci var.")

                kalan = ogrenci_sayisi

                # Her derslik için yeni sınav oluştur
                for derslik_id, derslik_adi, kapasite in derslikler:
                    if kalan <= 0:
                        break
                    # 🔹 Ders bazlı süreleri kısıtlardan çek
                    ders_sureleri = self.kisitlar.get("ders_sureleri", {})

                    # 🔹 Öncelikle kısıtlarda özel süre varsa onu al, yoksa DB veya default değeri kullan
                    if ders_id in ders_sureleri:
                        sure = ders_sureleri[ders_id]
                    else:
                        cur.execute(
                            "SELECT sure FROM sinav WHERE ders_id = %s LIMIT 1;", (ders_id,))
                        row = cur.fetchone()
                        sure = row[0] if row else self.sure  # default 75

                    cur.execute("""
                        INSERT INTO sinav (ders_id, tarih, saat, sure)
                        VALUES (%s, %s, %s, %s)
                        RETURNING sinav_id;
                    """, (ders_id, tarih, saat, sure))
                    sinav_id = cur.fetchone()[0]

                    # 2️⃣ O sınavı derslikle eşleştir
                    cur.execute("""
                        INSERT INTO sinav_derslik (sinav_id, derslik_id)
                        VALUES (%s, %s)
                        ON CONFLICT DO NOTHING;
                    """, (sinav_id, derslik_id))

                    kalan -= kapasite
                    print(
                        f"[ATAMA] sinav_id={sinav_id} -> {derslik_adi} ({kapasite}) eklendi, kalan: {max(kalan, 0)}")

            conn.commit()
            conn.close()

            print("\n[OK] Tüm sınavlar ve derslik atamaları başarıyla oluşturuldu.")
            QMessageBox.information(
                self, "Tamamlandı",
                "Her derslik için ayrı sınav oluşturuldu ve veritabanına kaydedildi."
            )

            # 8️⃣ Planı belleğe al
            self.plan = plan
            self.btn_kaydet.setEnabled(True)
            print("[DEBUG] Plan belleğe kaydedildi, Kaydet butonu aktif.")

        except Exception as e:
            import traceback
            print("\n[HATA][otomatik_planla] ->", e)
            traceback.print_exc()
            QMessageBox.critical(
                self, "Hata", f"Otomatik planlama başarısız:\n{e}")

    # ------------------ Yalnızca kontrol amaçlı plan_kaydet ------------------

    def plan_kaydet(self):
        print("[TRACE] plan_kaydet() çağrıldı")

        """Veritabanındaki mevcut planı doğrular (yeniden kayıt yapmaz)."""
        if not self.plan:
            QMessageBox.warning(
                self, "Uyarı", "Kaydedilecek sınav planı bulunamadı!")
            return

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SET search_path TO bilgisayar;")

            # 🔹 Kayıt sayılarını doğrula
            cur.execute("SELECT COUNT(*) FROM sinav;")
            sinav_sayisi = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM sinav_derslik;")
            derslik_sayisi = cur.fetchone()[0]
            conn.close()

            print(
                f"[OK] plan_kaydet doğrulama tamam: {sinav_sayisi} sınav, {derslik_sayisi} derslik ataması var.")
            QMessageBox.information(
                self,
                "Bilgi",
                f"Veritabanında {sinav_sayisi} sınav ve {derslik_sayisi} derslik ataması mevcut.\n"
                "Yeni bir ekleme yapılmadı."
            )

        except Exception as e:
            print(f"[HATA][plan_kaydet] -> {e}")
            QMessageBox.critical(
                self, "Hata", f"plan_kaydet çalıştırılamadı:\n{e}")
