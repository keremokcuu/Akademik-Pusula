"""Veri hattının ortak adımları: toplanan adayları kuyruğa almak, bir programın yeni dönemini yayınlamak,
takip edenlere haber vermek.

İlke: makine bulur, insan onaylar. Toplayıcılar ve nöbetçi hiçbir şeyi kendiliğinden yayınlamaz
(kaynak sources.json'da "otomatik": true ile işaretlenmedikçe); her şey /yonetim/veri kuyruğuna düşer.
"""

from flask import current_app

from .. import repository as repo
from . import mailer


def ingest(items, source):
    """Toplayıcıdan gelen ilanları işler. -> (yeni, zaten_vardı)
    Yeni = yayınlanan + kuyruğa alınan. Aynı link yayındaysa ya da kuyruktaysa (yok sayılmış olsa bile) tekrar önerilmez."""
    new = dup = 0
    for it in items:
        if repo.link_known(it["link"]):
            dup += 1
            continue
        if source.get("otomatik"):
            opp_id, _ = repo.add_opportunity(
                it["title"], it["kategori"], it["deadline"], it["link"], it["description"], source.get("etiketler", ""),
                kaynak_turu="resmi", source_url=it["source_url"], min_gpa=it.get("min_gpa"),
            )
            new += opp_id is not None
            dup += opp_id is None
        else:
            qid = repo.queue_add(
                "aday", f"aday:{it['link']}", it["title"], it["link"],
                {"kaynak": source.get("name", ""), "kategori": it["kategori"], "deadline": it["deadline"],
                 "description": it["description"], "source_url": it["source_url"], "min_gpa": it.get("min_gpa"),
                 "etiketler": source.get("etiketler", "")},
            )
            new += qid is not None
            dup += qid is None
    return new, dup


def ingest_events(items, source):
    """Üniversite etkinlik toplayıcısından gelenleri işler (varsayılan: kuyruğa 'etkinlik_aday'). -> (yeni, zaten_vardı)"""
    new = dup = 0
    for it in items:
        if repo.event_link_known(it["link"]):
            dup += 1
            continue
        if source.get("otomatik"):
            eid = repo.add_event(it["title"], it["kategori"], it["date"], it["location"], it.get("universite", ""),
                                 it["description"], it["link"])
            new += eid is not None
            dup += eid is None
        else:
            qid = repo.queue_add("etkinlik_aday", f"etkinlik:{it['link']}", it["title"], it["link"],
                                 {"kaynak": source.get("universite") or source.get("name", ""), "kategori": it["kategori"],
                                  "tarih": it["date"], "description": it["description"], "yer": it["location"],
                                  "universite": it.get("universite", "")})
            new += qid is not None
            dup += qid is None
    return new, dup


def notify_followers(program, opp_id, title, deadline):
    """Programı takip edenlere 'başvurular açıldı' e-postası. -> gönderilen kişi sayısı"""
    site = current_app.config.get("SITE_URL", "")
    d = deadline.split("-")
    gun = f"{d[2]}.{d[1]}.{d[0]}" if len(d) == 3 else deadline
    n = 0
    for u in repo.program_followers(program["id"]):
        body = (f"Merhaba {u['ad_soyad']},\n\n"
                f"Takip ettiğin \"{program['ad']}\" için başvurular açıldı.\n\n"
                f"{title}\nSon başvuru: {gun}\n{site}/ilan/{opp_id}\n\n"
                f"Bu programın bildirimlerini kapatmak için: {site}/programlar\n")
        mailer.send(u["email"], f"Başvurular açıldı: {program['ad']}", body)
        n += 1
    return n


def publish_cycle(program, title, deadline, link, description="", tags=None, kaynak_turu="resmi"):
    """Bir programın yeni dönemini ilan olarak yayınlar ve takip edenlere haber verir. -> (opp_id, zaten_vardı_id)"""
    opp_id, dup = repo.add_opportunity(
        title, program["kategori"] or "Fırsat", deadline, link or program["resmi_url"],
        description or program["aciklama"], program["etiketler"] if tags is None else tags,
        kaynak_turu=kaynak_turu, source_url=program["izle_url"] or program["resmi_url"], program_id=program["id"],
    )
    if opp_id is not None:
        notify_followers(program, opp_id, title, deadline)
    return opp_id, dup


def admin_digest():
    """Kuyrukta bekleyen iş varsa yöneticilere kısa özet e-postası atar. -> gönderildi mi"""
    counts = repo.queue_counts()
    admins = current_app.config.get("ADMIN_EMAILS", [])
    if not counts or not admins:
        return False
    labels = dict(QUEUE_LABELS)
    lines = [f"- {labels.get(k, k)}: {v}" for k, v in sorted(counts.items())]
    body = ("Akademik Pusula veri kuyruğunda inceleme bekleyenler:\n\n" + "\n".join(lines)
            + f"\n\nİncele: {current_app.config.get('SITE_URL', '')}/yonetim/veri\n")
    for a in admins:
        mailer.send(a, f"Veri kuyruğu: {sum(counts.values())} iş bekliyor", body)
    return True


QUEUE_LABELS = [
    ("degisti", "Program sayfası değişti"),
    ("beklenen", "Açılması beklenen program"),
    ("aday", "Toplayıcıdan yeni aday"),
    ("etkinlik_aday", "Üniversite etkinliği adayı"),
    ("olu_link", "Çalışmayan link"),
    ("eski", "Uzun süredir doğrulanmadı"),
    ("erisilemiyor", "İzlenen sayfaya ulaşılamıyor"),
]
