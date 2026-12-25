// Ortak yardımcılar: tarih biçimi (gün.ay.yıl) ve ilan kaydetme.
function trDate(s) {
    const p = String(s || '').split('-');
    return p.length === 3 ? p[2] + '.' + p[1] + '.' + p[0] : s;
}

function toggleSave(btn, title, kategori, deadline, tags, id) {
    let saved = [];
    try { saved = JSON.parse(localStorage.getItem('savedOpps') || '[]'); } catch (e) { saved = []; }
    const i = saved.findIndex(function (x) { return x.title === title; });
    const svg = btn.querySelector('svg');
    // kapak üstündeki düğmeler (kartlar) yarı saydam koyu, diğerleri gri
    const off = btn.classList.contains('kapak-btn') ? ['bg-black/25', 'text-white'] : ['bg-slate-100', 'text-slate-400'];
    if (i >= 0) {
        saved.splice(i, 1);
        btn.classList.remove('bg-teal-600', 'text-white', 'shadow-md');
        btn.classList.add.apply(btn.classList, off);
        if (svg) svg.setAttribute('fill', 'none');
    } else {
        saved.push({ id: id, title: title, kategori: kategori, deadline: deadline, tags: tags });
        btn.classList.remove('bg-slate-100', 'text-slate-400', 'bg-black/25');
        btn.classList.add('bg-teal-600', 'text-white', 'shadow-md');
        if (svg) svg.setAttribute('fill', 'currentColor');
    }
    localStorage.setItem('savedOpps', JSON.stringify(saved));
    if (window.AP_LOGGED_IN && Number.isInteger(id)) {
        fetch('/api/kaydet/' + id, { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRF-Token': window.AP_CSRF } }).catch(function () {});
    }
    const c = document.getElementById('saved-count');
    if (c) c.innerText = saved.length;
}
