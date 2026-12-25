"""Güvenilirlik rozeti: ilanın bilgisi ne kadar doğrulanmış? (kaynak linki + verified_at'e dayalı)"""

from datetime import date, datetime

STALE_DAYS = 45  # bu süreden eski doğrulama "güncel olmayabilir" sayılır


def _age_days(verified_at, today):
    try:
        return (today - datetime.fromisoformat(str(verified_at)[:10]).date()).days
    except ValueError:
        return None


def level(opp, today=None):
    """-> (anahtar, etiket, açıklama). Anahtar: demo | resmi | topluluk | dogrulanmadi"""
    today = today or date.today()
    if opp["is_demo"]:
        return ("demo", "Örnek veri", "Gerçek bir ilan olmayabilir; başvurmadan önce resmî kaynaktan doğrulayın.")
    has_source = str(opp["source_url"] or opp["link"] or "").startswith(("http://", "https://"))
    age = _age_days(opp["verified_at"], today) if opp["verified_at"] else None
    stale = age is not None and age > STALE_DAYS
    kind = opp["kaynak_turu"] if "kaynak_turu" in opp.keys() else ""
    if kind == "resmi" and has_source:
        note = "Resmî kaynaktan alındı"
        if age is not None:
            note += f"; son kontrol {age} gün önce" if age else "; bugün kontrol edildi"
        if stale:
            return ("resmi", "Resmî kaynak (kontrol eski)", note + ". Başvurmadan önce duyuruyu yeniden açıp doğrulayın.")
        return ("resmi", "Resmî kaynak doğrulandı", note + ".")
    if kind == "topluluk":
        return ("topluluk", "Topluluk onaylı", "Bir kullanıcı gönderdi, yönetici bağlantıyı inceleyip onayladı. Resmî duyuruyu yine de kontrol edin.")
    return ("dogrulanmadi", "Doğrulanmadı", "Bu ilanın kaynağı henüz doğrulanmadı.")
