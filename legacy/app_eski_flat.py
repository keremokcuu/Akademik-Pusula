from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from database import DatabaseManager

app = Flask(__name__)
app.secret_key = "akademik_pusula_gizli_anahtar_2026" # Session (oturum) güvenliği için gerekli

db = DatabaseManager()

def db_query(query, params=()):
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    data = cursor.fetchall()
    conn.close()
    return data

@app.route('/', methods=['GET', 'POST'])
def index():
    all_opps = db_query("SELECT * FROM opportunities")
    
    # Kullanıcı arama yaptıysa onu göster
    if request.method == 'POST':
        user_tags = request.form.get('user_tags', '')
        if user_tags:
            all_opps = [row for row in all_opps if any(user_tags.lower() in str(cell).lower() for cell in row)]
    else:
        # Arama yapılmadıysa kritik ilanları filtreleyelim
        today = datetime.strptime('2026-09-27', '%Y-%m-%d')
        kritik_opps = []
        for opp in all_opps:
            try:
                deadline = datetime.strptime(opp[3], '%Y-%m-%d')
                diff = (deadline - today).days
                if 0 <= diff <= 15:  # 15 gün içinde süresi bitecekler
                    kritik_opps.append(opp)
            except:
                pass
        
        if len(kritik_opps) >= 4:
            all_opps = kritik_opps[:8]
        else:
            all_opps = all_opps[:8]
            
    return render_template('index.html', all_opps=all_opps, active='home')

@app.route('/tum-firsatlar')
def tum_firsatlar():
    opps = db_query("SELECT * FROM opportunities")
    return render_template('kategori.html', title="Tüm İlanlar", opps=opps, active='tum')

@app.route('/stajlar')
def stajlar():
    search = request.args.get('search', '').lower()
    bolum = request.args.get('bolum', '').lower()
    
    all_opps = db_query("SELECT * FROM opportunities")
    opps = [row for row in all_opps if 'staj' in str(row[2]).lower() or 'staj' in str(row[1]).lower() or 'staj' in str(row[5]).lower()]
    
    if search:
        opps = [row for row in opps if any(search in str(cell).lower() for cell in row)]
    if bolum and bolum != 'tümü':
        opps = [row for row in opps if bolum in str(row[5]).lower() or bolum in str(row[1]).lower() or bolum in str(row[6]).lower()]
        
    return render_template('kategori.html', title="Staj Programları", opps=opps, active='staj', search_val=search, selected_bolum=bolum)

@app.route('/burslar')
def burslar():
    all_opps = db_query("SELECT * FROM opportunities")
    opps = [row for row in all_opps if any('burs' in str(cell).lower() for cell in row)]
    return render_template('kategori.html', title="Burs Programları", opps=opps, active='burs')

@app.route('/teknofest')
def teknofest():
    all_opps = db_query("SELECT * FROM opportunities")
    opps = [row for row in all_opps if any(keyword in str(cell).lower() for cell in row for keyword in ['teknofest', 'yarışma', 'proje', 'tubitak', 'tübitak'])]
    return render_template('kategori.html', title="TEKNOFEST & Projeler", opps=opps, active='tekno')

@app.route('/etkinlikler')
def etkinlikler():
    events = db_query("SELECT * FROM events")
    return render_template('etkinlikler.html', events=events, active='events')

@app.route('/kaydedilenler')
def kaydedilenler():
    return render_template('kaydedilenler.html', active='saved')


# ==========================================
# YENİ EKLENEN KULLANICI KAYIT VE GİRİŞ ROTALARI
# ==========================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        ad_soyad = request.form['ad_soyad']
        email = request.form['email']
        # Şifreyi güvenli hale getirmek için hashliyoruz
        sifre = generate_password_hash(request.form['sifre'])
        tc_kimlik = request.form['tc_kimlik']
        telefon = request.form['telefon']
        universite = request.form['universite']
        bolum = request.form['bolum']
        sinif = request.form['sinif']
        gpa = request.form['gpa']
        
        # Veritabanına kaydet
        basarili = db.add_user(ad_soyad, email, sifre, tc_kimlik, telefon, universite, bolum, sinif, gpa)
        
        if basarili:
            return redirect(url_for('login'))
        else:
            return "Bu e-posta adresi ile zaten kayıt olunmuş dostum!"
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        sifre = request.form['sifre']
        
        user = db.get_user_by_email(email)
        
        if user and check_password_hash(user['sifre'], sifre):
            session['user_id'] = user['id']
            session['user_name'] = user['ad_soyad']
            return redirect(url_for('index'))
        else:
            return "E-posta veya şifre hatalı!"
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(debug=True)