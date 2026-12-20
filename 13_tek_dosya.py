# ---------------------------------------------------------------
# Arayüzü paylaşmak için tek dosya
# ---------------------------------------------------------------
with open("arayuz.html", encoding="utf-8") as f:
    sayfa = f.read()
with open("arayuz_veri.js", encoding="utf-8") as f:
    veri = f.read()

etiket = '<script src="arayuz_veri.js"></script>'
if etiket not in sayfa:
    raise SystemExit("arayuz.html içinde veri satırı bulunamadı. Güncel arayuz.html'yi kullanın.")

sayfa = sayfa.replace(etiket, "<script>\n" + veri + "\n</script>")

with open("Faiz_Enflasyon_Simulatoru.html", "w", encoding="utf-8") as f:
    f.write(sayfa)

print("Kaydedildi: Faiz_Enflasyon_Simulatoru.html")
print("Bu tek dosyayı hocanıza gönderebilirsiniz.")
