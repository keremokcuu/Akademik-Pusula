/* Aranabilir bölüm kutusu: yazdıkça gruplu listeyi süzer (Türkçe harf duyarsız), oklar/Enter/Esc ile kullanılır. */
(function () {
    function katla(s) {
        return String(s || '').toLocaleLowerCase('tr').replace(/ç/g, 'c').replace(/ğ/g, 'g').replace(/ı/g, 'i')
            .replace(/ö/g, 'o').replace(/ş/g, 's').replace(/ü/g, 'u').replace(/â/g, 'a').replace(/î/g, 'i').replace(/û/g, 'u');
    }
    function kur(kok) {
        var gizli = kok.querySelector('input[type=hidden]'), girdi = kok.querySelector('.bs-girdi'), liste = kok.querySelector('.bs-liste');
        var temizle = kok.querySelector('.bs-temizle'), form = kok.closest('form');
        var gruplar = JSON.parse(kok.querySelector('.bs-veri').textContent), secenekler = [], aktif = -1;

        function sec(ad) {
            gizli.value = ad; girdi.value = ad; kapat();
            temizle.classList.toggle('hidden', !ad);
            if (form && kok.dataset.otomatik === '1') form.submit();
        }
        function kapat() { liste.classList.add('hidden'); girdi.setAttribute('aria-expanded', 'false'); aktif = -1; }
        function vurgula(i) {
            secenekler.forEach(function (el, j) { el.classList.toggle('bg-teal-50', j === i); el.setAttribute('aria-selected', j === i ? 'true' : 'false'); });
            aktif = i;
            if (secenekler[i]) secenekler[i].scrollIntoView({ block: 'nearest' });
        }
        function satir(ad, etiket, ek) {
            var b = document.createElement('button');
            b.type = 'button'; b.setAttribute('role', 'option');
            b.className = 'w-full text-left px-4 py-2 text-sm text-slate-700 hover:bg-teal-50 cursor-pointer ' + (ek || '');
            b.textContent = etiket;
            b.addEventListener('mousedown', function (e) { e.preventDefault(); sec(ad); });
            secenekler.push(b);
            return b;
        }
        function ciz() {
            var q = katla(girdi.value.trim());
            if (q === katla(gizli.value)) q = '';  // seçili adı yeniden yazmışsa her şeyi göster
            liste.innerHTML = ''; secenekler = [];
            liste.appendChild(satir('', 'Tüm bölümler', 'font-semibold text-teal-700'));
            var sayi = 0;
            gruplar.forEach(function (g) {
                var uyan = g.bolumler.filter(function (b) { return !q || katla(b).indexOf(q) >= 0 || katla(g.grup).indexOf(q) >= 0; });
                if (!uyan.length) return;
                var h = document.createElement('p');
                h.className = 'px-4 pt-3 pb-1 text-[11px] font-bold uppercase tracking-wider text-slate-400';
                h.textContent = g.grup + ' (' + uyan.length + ')';
                liste.appendChild(h);
                uyan.forEach(function (b) { liste.appendChild(satir(b, b)); sayi++; });
            });
            if (!sayi) {
                var yok = document.createElement('p');
                yok.className = 'px-4 py-3 text-sm text-slate-500';
                yok.textContent = 'Listede yok. Enter\'a basarsan "' + girdi.value.trim() + '" kelimesiyle aranır.';
                liste.appendChild(yok);
            }
            liste.classList.remove('hidden'); girdi.setAttribute('aria-expanded', 'true');
            vurgula(q && secenekler.length > 1 ? 1 : -1);
        }
        girdi.addEventListener('focus', function () { girdi.select(); ciz(); });
        girdi.addEventListener('input', ciz);
        girdi.addEventListener('keydown', function (e) {
            if (e.key === 'ArrowDown') { e.preventDefault(); if (liste.classList.contains('hidden')) ciz(); vurgula(Math.min(aktif + 1, secenekler.length - 1)); }
            else if (e.key === 'ArrowUp') { e.preventDefault(); vurgula(Math.max(aktif - 1, 0)); }
            else if (e.key === 'Enter') {
                e.preventDefault();
                if (aktif >= 0 && secenekler[aktif]) secenekler[aktif].dispatchEvent(new MouseEvent('mousedown'));
                else sec(girdi.value.trim());  // listede olmayan kelimeyle serbest arama
            } else if (e.key === 'Escape') { girdi.value = gizli.value; kapat(); }
        });
        girdi.addEventListener('blur', function () { setTimeout(function () { girdi.value = gizli.value; kapat(); }, 120); });
        temizle.addEventListener('click', function () { sec(''); });
    }
    document.addEventListener('DOMContentLoaded', function () { document.querySelectorAll('.bolum-sec').forEach(kur); });
})();
