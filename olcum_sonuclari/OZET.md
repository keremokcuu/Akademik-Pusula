# Ölçüm özeti

## 1. Asistan (30 soru)

| Yöntem | Model / tarih | İlan kesinliği | İlan anma@6 | Site soruları doğru | Cevapsızda ilan uydurmama | "Bilmiyorum" diyen (cevapsız) | Uydurma ilan no | Yanlış tarih | Hata | Ort. süre (sn) |
|---|---|---|---|---|---|---|---|---|---|---|
| Kural tabanlı | - 2026-12-25 | 0.71 | 0.83 | 1/8 | 0/6 | 2/6 | 0 | 0 | 0 | 0.00 |
| Groq | ölçülmedi | | | | | | | | | |
| Gemini | gemini-3.5-flash-lite 2026-12-25 | 0.84 | 0.63 | 3/8 | 6/6 | 6/6 | 0 | 0 | 0 | 2.99 |

## 2. Sana uygun ilanlar (8 profil)

| Yöntem | Kesinlik@5 | Anma@8 | Boş dönen profil | Hata |
|---|---|---|---|---|
| Eski bölüm eşleştirmesi (2026-12-25) | 0.70 | 0.20 | 2/8 | 0 |
| Groq | ölçülmedi | | | |
| Gemini (2026-12-25) | 0.63 | 0.42 | 2/8 | 2 |

## 3. Gizlilik maskelemesi

21 farklı yazım biçiminden 0 tanesi maskelemeden sızdı (2026-12-25).
