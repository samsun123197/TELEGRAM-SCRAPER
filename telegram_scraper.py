import re
import asyncio
import sys
import os
from telethon.sync import TelegramClient
from telethon.errors import SessionPasswordNeededError, ChannelPrivateError, PeerIdInvalidError

# --- AYARLAR ---
# Bu kısımda sadece dosya adları kalır.

# Kanal ID'lerinin okunacağı dosyanın adı (Seçenek 2 için)
CHANNEL_ID_FILE = 'Kanal_ID.txt' 

# ÇIKTI DOSYALARININ ADLARI
OUTPUT_FINAL_LINKS = 'TUM_BENZERSIZ_LINKLER.txt'
OUTPUT_FINAL_USER_PASS = 'TUM_BENZERSIZ_USER_PASS.txt' 

# Regex Deseni 1: SADECE HARİCİ LİNKLER (Tüm URL'leri çeker)
url_regex = r'https?://[^\s()<>]+|www\.[^\s()<>]+'

# Regex Deseni 2: URL İÇİNDEN USERNAME ve PASSWORD parametrelerini yakalar
user_pass_param_regex = re.compile(
    r'username=([^&]+).*?&password=([^&]+)', 
    re.IGNORECASE | re.DOTALL
)

# -------------------------

def get_channel_inputs():
    """Kullanıcıdan kanal ID/URL'lerinin nasıl alınacağını sorar ve bir liste döndürür."""
    channel_list = []
    
    while True:
        print("\n--- KANAL KİMLİĞİ GİRİŞ SEÇENEKLERİ ---")
        
        # Alt alta görünecek seçenekler
        print("1: Kendim gireceğim (Tek Kanal)")
        print("2: Dosyadan al (Çoklu Kanal)")
        
        # Sadece seçim girdisi
        choice = input("Seçiminiz (1/2): ").strip()

        if choice == '1':
            # Kullanıcıdan tek kanal ID/URL girişi
            channel_input = input("Lütfen Kanal ID'sini/URL'sini girin (Örn: -100..., @kanaladi, veya https://web.telegram.org/a/#-100..._272): ").strip()
            if channel_input:
                channel_list.append(channel_input)
                break
            else:
                print("⚠️ Kanal Kimliği/URL'si boş bırakılamaz.")
        
        elif choice == '2':
            # Dosyadan ID/URL okuma
            if not os.path.exists(CHANNEL_ID_FILE):
                print(f"❌ Hata: '{CHANNEL_ID_FILE}' dosyası bulunamadı. Lütfen aynı dizine ekleyip tekrar deneyin.")
                continue
            
            try:
                with open(CHANNEL_ID_FILE, 'r', encoding='utf-8') as f:
                    channel_list = [line.strip() for line in f if line.strip()]
                
                if not channel_list:
                    print(f"⚠️ '{CHANNEL_ID_FILE}' dosyası boş. Lütfen içine kanal kimliklerini/URL'lerini ekleyin.")
                    continue
                
                print(f"✅ '{CHANNEL_ID_FILE}' dosyasından {len(channel_list)} adet kimlik/URL okundu.")
                break
            except Exception as e:
                print(f"❌ Dosya okuma hatası: {e}")
                continue
        
        else:
            print("⚠️ Geçersiz seçim. Lütfen sadece '1' veya '2' girin.")

    return channel_list

def parse_channel_id(channel_input):
    """Gelen input'u Telethon'un kullanabileceği formata dönüştürür."""
    
    if isinstance(channel_input, str):
        # Adım 0: URL temizleme
        if channel_input.startswith("https://") or channel_input.startswith("http://"):
            if "#" in channel_input:
                channel_input = channel_input.split("#")[-1] 
            
        # Adım 1: Mesaj ID'si ayrıştırması
        if '_' in channel_input:
            try:
                channel_id_str = channel_input.split('_')[0]
                channel_input = channel_id_str
            except:
                pass
            
        # Adım 2: Stringi int'e dönüştürme (ID'ler için)
        if channel_input.lstrip('-').isdigit():
            try:
                return int(channel_input)
            except ValueError:
                return None
        else:
            return channel_input
            
    return channel_input

async def process_channel(client, channel_input, message_limit, global_link_set, global_user_pass_set):
    """
    Tek bir kanal için mesaj çekme işlemini gerçekleştirir, linkleri ve link içindeki
    user:pass formatlarını ilgili global setlere ekler.
    """
    channel_username = parse_channel_id(channel_input)
    if channel_username is None:
        return

    try:
        channel = await client.get_entity(channel_username)
        
        limit_display = message_limit if message_limit else 'Tümü'
        print(f"\n=======================================================")
        print(f"🔄 Kanal Başlatılıyor: '{channel.title}' (ID: {channel_username})")
        print(f"🔄 Çekilecek Limit: {limit_display} mesaj.")
        
        local_link_count = 0
        local_user_pass_count = 0
        message_count = 0
        
        async for message in client.iter_messages(channel, limit=message_limit):
            if message.text:
                text = message.text
                
                # 1. Tüm harici linkleri bul
                found_urls = re.findall(url_regex, text)
                
                if found_urls:
                    local_link_count += len(found_urls)
                    global_link_set.update(found_urls) 
                    
                    # 2. Her linkin içinde user/pass parametrelerini ara
                    for url in found_urls:
                        # User/Pass regex'ini link üzerinde çalıştır
                        matches = user_pass_param_regex.findall(url)
                        
                        for match in matches:
                            # match (username, password) tuple'ı döndürür
                            username, password = match
                            # İstenen formatta birleştir
                            user_pass_entry = f"{username}:{password}"
                            
                            # Global sete ekle
                            global_user_pass_set.add(user_pass_entry)
                            local_user_pass_count += 1
                
            message_count += 1
            if message_count % 100 == 0:
                print(f"➡️ {message_count} mesaj incelendi...", end='\r')

        print(f"\n✔️ Toplam {message_count} mesaj incelendi. Bu kanaldan {local_link_count} link ve {local_user_pass_count} user:pass formatı bulundu.")
        print(f"=======================================================")


    except ChannelPrivateError:
        print(f"❌ Hata: '{channel_input}' özel bir kanal/gruptur ve hesabınızın buraya erişimi yok.")
    except PeerIdInvalidError:
        print(f"❌ Hata: '{channel_input}' geçersiz veya Telegram'da mevcut değil.")
    except Exception as e:
        print(f"❌ Mesajları çekerken veya kaydederken beklenmeyen bir hata oluştu: {e}")


async def main():
    
    # --- AÇILIŞ MESAJI ---
    print("\n" + "="*50)
    print("\033[1;32m ozgurkoc ve GEMINI işbirliği ile kodlanmıştır. \033[0m")
    print("="*50 + "\n")

    # --- YENİ BÖLÜM: API BİLGİLERİNİ ALMA ---
    print("\n--- TELEGRAM API BİLGİLERİ GİRİŞİ ---")
    print("API ID ve API Hash bilgilerinizi almak için lütfen tarayıcınızda https://my.telegram.org/apps adresine giriş yapın.")
    print("-" * 40)
    
    api_id_input = input("Lütfen API ID'nizi girin: ").strip()
    api_hash_input = input("Lütfen API Hash'inizi girin: ").strip()
    phone_number_input = input("Lütfen Telefon Numaranızı girin (Örn: +905xxxxxxxxx): ").strip()
    
    try:
        # API ID'nin tamsayı (int) olmasını sağlıyoruz
        api_id = int(api_id_input)
    except ValueError:
        print("❌ Hata: API ID geçerli bir sayı olmalıdır. İşlem sonlandırıldı.")
        return
    
    # Tüm benzersiz verileri tutacak SET yapıları
    all_unique_links = set()
    all_unique_user_pass = set() 
    
    # --- 1. KANAL LİSTESİNİ BELİRLEME ---
    channel_inputs = get_channel_inputs()
    if not channel_inputs:
        print("İşlem sonlandırıldı: Herhangi bir kanal Kimliği belirlenemedi.")
        return

    # --- 2. DİNAMİK MESAJ LİMİTİ GİRİŞİ ---
    message_limit = None 
    while True:
        limit_input = input("\n❓ Her kanaldan kaç mesaj çekmek istiyorsunuz? (Tüm mesajlar için '0' veya Enter): ").strip()
        if not limit_input or limit_input == '0':
            message_limit = None
            break
        try:
            limit = int(limit_input)
            if limit > 0:
                message_limit = limit
                break
            else:
                print("Lütfen pozitif bir sayı giriniz.")
        except ValueError:
            print("Lütfen geçerli bir sayı giriniz.")

    # --- 3. TELEGRAM BAĞLANTISI ---
    # Kullanıcıdan alınan dinamik değerler kullanılıyor
    client = TelegramClient('my_session', api_id, api_hash_input)

    try: 
        # Kullanıcıdan alınan dinamik telefon numarası kullanılıyor
        await client.start(phone=phone_number_input)
        
        if await client.is_user_authorized():
            print("✅ Oturum başarıyla açıldı. Toplam kanal sayısı: " + str(len(channel_inputs)))
        else:
            print("❗ Oturum açma başarısız. Lütfen API bilgilerinizi ve telefon numaranızı kontrol edin.")
            return

        # --- 4. KANAL LİSTESİNDE DÖNGÜ ---
        for channel_input in channel_inputs:
            await process_channel(client, channel_input, message_limit, all_unique_links, all_unique_user_pass)

        # --- 5. TOPLU KAYIT İŞLEMİ ---
        
        # --- A. LİNK KAYDI ---
        total_unique_links_count = len(all_unique_links)
        print(f"\n\n=======================================================")
        print(f"✨ TÜM İŞLEMLER TAMAMLANDI")
        print(f"📊 Toplam Benzersiz Link Sayısı: {total_unique_links_count} adet.")
        if total_unique_links_count > 0:
            with open(OUTPUT_FINAL_LINKS, 'w', encoding='utf-8') as f:
                for link in sorted(all_unique_links):
                    f.write(link + '\n')
            print(f"💾 Linkler '{OUTPUT_FINAL_LINKS}' dosyasına kaydedildi.")
        else:
            print("⚠️ İncelenen mesajlarda hiç harici link bulunamadı.")

        # --- B. USER:PASS KAYDI ---
        total_unique_up_count = len(all_unique_user_pass)
        print(f"📊 Toplam Benzersiz Kullanıcı:Şifre Sayısı: {total_unique_up_count} adet.")
        if total_unique_up_count > 0:
            with open(OUTPUT_FINAL_USER_PASS, 'w', encoding='utf-8') as f:
                for entry in sorted(all_unique_user_pass):
                    f.write(entry + '\n')
            print(f"💾 Kullanıcı:Şifreler '{OUTPUT_FINAL_USER_PASS}' dosyasına kaydedildi.")
        else:
            print("⚠️ İncelenen mesajlarda hiç Kullanıcı:Şifre formatı bulunamadı.")
            
        print(f"=======================================================")


    except SessionPasswordNeededError:
        print("❗ İki Adımlı Doğrulama (2FA) etkin. Lütfen kodu düzenleyerek 'client.start()' çağrısına 'password' parametresini ekleyin veya oturum açtıktan sonra tekrar deneyin.")
    except Exception as e:
        print(f"❌ Telegram'a bağlanırken beklenmeyen bir hata oluştu: {e}")

    finally: 
        if client.is_connected():
            await client.disconnect()
            print("\n👋 Telegram bağlantısı kesildi.")

# Asyncio ile kodu çalıştırıyoruz
if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nİşlem kullanıcı tarafından durduruldu.")
        sys.exit(0)