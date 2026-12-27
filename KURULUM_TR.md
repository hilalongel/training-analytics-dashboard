# Mac’te çalıştırma

Python 3.12 ve çalışan bir MySQL 8.4 sunucusu gerekir. ZIP’i aç. Terminal’de `cd ` yazıp klasörü Terminal’e sürükle ve Enter’a bas. Komutları proje klasöründe çalıştır.

## 1. İlk kurulum

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
mysql -u root -p < sql/schema.sql
mysql -u root -p
```

MySQL yönetici parolanı gir. Workbench kullanıyorsan son iki komut yerine yerel bağlantında sql/schema.sql dosyasını bir kez çalıştırıp bir sorgu sekmesi açabilirsin. Şema yalnızca training_synthetic_demo veritabanı için tasarlandı. Aynı isimle önceden oluşturulmuş bir veritabanı varsa kurulumdan önce kontrol et.

Aşağıdaki örnek parola yerine yeni bir yerel parola kullan. Komutları MySQL içinde çalıştır.

```sql
CREATE USER 'training_demo'@'localhost' IDENTIFIED BY '<yeni-yerel-parola>';
GRANT SELECT, INSERT ON training_synthetic_demo.* TO 'training_demo'@'localhost';
```

Terminalde MySQL’den çıkmak için `exit` yaz. `open -e .env` ile ayar dosyasını aç ve DB_PASSWORD satırına kendi belirlediğin parolayı ekle. .env dosyasını kesinlikle paylaşma.

```sh
python src/load_mysql.py
python src/validation_tests.py
```

Excel ve CSV dosyaları hazır. Yükleme yalnızca bir kez yapılır. Test sonucunda 11/11 görmelisin.

## 2. Her açılışta

İlk Terminal’de proje klasöründe

```sh
source .venv/bin/activate
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

İkinci Terminal’de yine proje klasöründe

```sh
source .venv/bin/activate
python src/smoke_test.py
python -m streamlit run src/streamlit_app.py --server.address 127.0.0.1
```

Tarayıcıdan http://127.0.0.1:8501 adresini aç. Employee Explorer ekranında SYN-E0001 kodunu dene. Durdurmak için iki Terminal’de de Ctrl+C kullan.
