/* Akademik Pusula asistanı: hem /asistan sayfası hem sağdaki yan sekme bunu kullanır.
   Kullanım: APAsistan.baglan({ log: el, form: el, input: el, csrf: '...', sakla: true })
   Yanıtlar /asistan/sor uç noktasından gelir (kural tabanlı; yalnızca sitedeki ilanlar).
   sakla: true ise konuşma sekme kapanana kadar sessionStorage'da tutulur (sayfa değişince kaybolmaz). */
(function () {
    var ANAHTAR = 'apAsistanGecmis';

    function trD(s) { var p = String(s).split('-'); return p.length === 3 ? p[2] + '.' + p[1] + '.' + p[0] : s; }
    function txt(s) { return document.createTextNode(s); }

    function oku() { try { return JSON.parse(sessionStorage.getItem(ANAHTAR) || '[]'); } catch (e) { return []; } }
    function yaz(g) { try { sessionStorage.setItem(ANAHTAR, JSON.stringify(g.slice(-30))); } catch (e) {} }

    function kullaniciBalonu(msg) {
        var d = document.createElement('div');
        d.className = 'ml-auto max-w-[85%] w-fit bg-teal-600 text-white rounded-2xl rounded-br-md px-4 py-2 text-sm';
        d.appendChild(txt(msg));
        return d;
    }

    function yanitBalonu(cevap) {
        var d = document.createElement('div');
        d.className = 'max-w-[92%] w-fit bg-white border border-slate-200 rounded-2xl rounded-bl-md px-4 py-3';
        var p = document.createElement('p'); p.className = 'text-sm text-slate-700 leading-relaxed whitespace-pre-line'; p.appendChild(txt(cevap.text)); d.appendChild(p);
        if (cevap.items && cevap.items.length) {
            var ul = document.createElement('ul'); ul.className = 'mt-2 space-y-1.5';
            cevap.items.forEach(function (o) {
                var li = document.createElement('li'), a = document.createElement('a');
                a.href = '/ilan/' + encodeURIComponent(o.id);
                a.className = 'block text-sm font-semibold text-teal-700 hover:underline leading-snug';
                a.appendChild(txt(o.title)); li.appendChild(a);
                var sp = document.createElement('span'); sp.className = 'text-xs text-slate-500';
                sp.appendChild(txt('Son gün ' + trD(o.deadline))); li.appendChild(sp);
                ul.appendChild(li);
            });
            d.appendChild(ul);
        }
        if (cevap.links && cevap.links.length) {
            var ul2 = document.createElement('ul'); ul2.className = 'mt-2 space-y-1';
            cevap.links.forEach(function (l) {
                if (String(l.url).charAt(0) !== '/') return;
                var li = document.createElement('li'), a = document.createElement('a');
                a.href = l.url; a.className = 'block text-sm font-semibold text-teal-700 hover:underline leading-snug';
                a.appendChild(txt('Oku: ' + l.title)); li.appendChild(a); ul2.appendChild(li);
            });
            d.appendChild(ul2);
        }
        var NOT = { hata: 'Yapay zekâ şu an yanıt vermedi; basit aramayla cevapladım.', limit: 'Günlük yapay zekâ sınırı doldu; basit aramayla cevapladım.' };
        if (NOT[cevap.neden]) {
            var n = document.createElement('p'); n.className = 'mt-2 text-xs text-slate-500'; n.appendChild(txt(NOT[cevap.neden])); d.appendChild(n);
        }
        return d;
    }

    function yaziyor() {
        var d = document.createElement('div');
        d.className = 'w-fit bg-white border border-slate-200 rounded-2xl rounded-bl-md px-4 py-3 text-sm text-slate-500';
        d.appendChild(txt('Bakıyorum…'));
        return d;
    }

    function baglan(o) {
        var gecmis = o.sakla ? oku() : [];
        function ekle(node) { o.log.appendChild(node); o.log.scrollTop = o.log.scrollHeight; node.scrollIntoView && o.sayfa && node.scrollIntoView({ block: 'end' }); }
        gecmis.forEach(function (m) { ekle(m.kim === 'ben' ? kullaniciBalonu(m.metin) : yanitBalonu(m.cevap)); });

        function sor(msg) {
            msg = String(msg || '').trim().slice(0, 200);
            if (!msg) return;
            ekle(kullaniciBalonu(msg));
            gecmis.push({ kim: 'ben', metin: msg });
            var bekle = yaziyor(); ekle(bekle);
            // son birkaç mesaj bağlam olarak gider (yapay zekâ konuşmayı sürdürebilsin)
            var onceki = gecmis.slice(0, -1).slice(-6).map(function (m) {
                return m.kim === 'ben' ? { rol: 'kullanici', metin: m.metin } : { rol: 'asistan', metin: (m.cevap && m.cevap.text) || '' };
            });
            fetch('/asistan/sor', {
                method: 'POST', credentials: 'same-origin',
                headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': o.csrf },
                body: JSON.stringify({ mesaj: msg, gecmis: onceki })
            }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
              .then(function (cevap) {
                  bekle.remove(); ekle(yanitBalonu(cevap));
                  gecmis.push({ kim: 'asistan', cevap: cevap });
                  if (o.sakla) yaz(gecmis);
              })
              .catch(function () { bekle.remove(); ekle(yanitBalonu({ text: 'Bir hata oluştu, sayfayı yenileyip tekrar dene.', items: [] })); });
        }

        o.form.addEventListener('submit', function (e) { e.preventDefault(); var m = o.input.value; o.input.value = ''; sor(m); });
        return {
            sor: sor,
            temizle: function () { gecmis = []; if (o.sakla) yaz(gecmis); while (o.log.firstChild) o.log.removeChild(o.log.firstChild); },
            bos: function () { return gecmis.length === 0; }
        };
    }

    window.APAsistan = { baglan: baglan };
})();
