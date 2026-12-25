"""E-posta bülteni: yalnızca izin veren kullanıcılara, yalnızca kendi kayıtları hakkında."""

from datetime import date

from .. import repository as repo
from ..services import mailer


def tr(d):
    p = str(d).split("-")
    return f"{p[2]}.{p[1]}.{p[0]}" if len(p) == 3 else d


def build(user, site, token_url, today=None):
    today = (today or date.today()).isoformat()
    deadlines, reminders = repo.digest_items(user["id"], today)
    if not deadlines and not reminders:
        return None
    lines = [f"Merhaba {user['ad_soyad']},", ""]
    if deadlines:
        lines.append("Önümüzdeki 7 gün içinde son günü olan ilanların:")
        lines += [f"  - {r['title']} (son gün {tr(r['deadline'])}) {site}/ilan/{r['id']}" for r in deadlines]
        lines.append("")
    if reminders:
        lines.append("Hatırlatma tarihi gelen başvuruların:")
        lines += [f"  - {r['title']} (hatırlatma {tr(r['hatirlatma'])}) {site}/ilan/{r['id']}" for r in reminders]
        lines.append("")
    lines += ["Başvurular kurumların kendi sayfasında yapılır; başvurmadan önce duyuruyu yeniden kontrol edin.", "",
              f"Bu e-postaları almak istemiyorsan tek tıkla çık: {token_url}"]
    return "\n".join(lines)


def send_all(app, today=None, dry_run=False):
    from ..blueprints.account import unsubscribe_token
    sent = 0
    with app.app_context():
        site = app.config["SITE_URL"]
        for u in repo.bulten_users():
            url = f"{site}/bulten-iptal/{unsubscribe_token(u['id'])}"
            body = build(u, site, url, today)
            if not body:
                continue
            if dry_run:
                print(f"--- {u['email']} ---\n{body}\n")
            else:
                mailer.send(u["email"], "Akademik Pusula: yaklaşan son günlerin", body,
                            headers={"List-Unsubscribe": f"<{url}>"})
            sent += 1
    return sent
