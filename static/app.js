/* Tampilan web: menerima status dari Python, memperbarui layar, dan memainkan suara. */
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const synth = new Synth();
const WARNA = ["#4ff0d8", "#ff8f70", "#ffc15e", "#8ee66b", "#6bc7ff", "#ff6f91", "#c79bff", "#4ff0d8"];
const LAGU = {
  video: ["J1", "J3", "TK", "J3"],
  dasar: ["J1", "J4", "J5", "J1"],
  pop: ["J1", "J5", "TK", "J4"],
  tangga: ["J1", "J2", "J3", "J4", "J5", "TK", "JTK", "JEMPOL"],
};
let konfig = null, status = null, tersambung = false, posisiLagu = 0, sampaiCoba = 0, gesturLalu = null;

const kirim = (url, isi) => fetch(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(isi),
}).then((r) => r.json()).catch(() => null);

const teksGestur = (id) => konfig.gestur.find((g) => g.id === id).teks;

function buatKartu() {
  const kunci = konfig.pengaturan.kunci;
  const wadah = $("#kartu");
  wadah.innerHTML = "";
  konfig.akor[kunci].forEach((a, i) => {
    const g = konfig.gestur.find((x) => x.derajat === i);
    const b = document.createElement("button");
    b.dataset.gestur = g.id;
    b.innerHTML = `<b>${a.nada}</b><span>${a.romawi}</span><small>${g.teks.replaceAll("+", " + ")}</small>`;
    b.onclick = async () => {
      await synth.nyalakan();
      sampaiCoba = performance.now() + 1500;
      synth.atur(null, 1);
      synth.volume(0.7);
      synth.coba(a);
    };
    wadah.appendChild(b);
  });
  $("#judulPapan").textContent = `Tangan kiri · ${kunci} mayor — jari memilih nada, miringkan untuk mayor/minor`;
}

function isiFormulir() {
  const kunci = $('[data-atur="kunci"]');
  kunci.innerHTML = Object.keys(konfig.akor).map((k) => `<option>${k}</option>`).join("");
  $$("[data-atur]").forEach((el) => {
    const nama = el.dataset.atur;
    const tulis = () => { const o = el.parentElement.querySelector("output"); if (o) o.textContent = el.value; };
    if (el.type === "checkbox") el.checked = konfig.pengaturan[nama];
    else el.value = konfig.pengaturan[nama];
    tulis();
    el.oninput = async () => {
      tulis();
      const nilai = el.type === "checkbox" ? el.checked : el.value;
      const baru = await kirim("/api/pengaturan", { [nama]: nilai });
      if (baru) { konfig.pengaturan = baru; if (nama === "kunci") buatKartu(); }
    };
  });
  $("#labelRekam").innerHTML = konfig.gestur.map((g) => `<option value="${g.id}">${g.teks}</option>`).join("");
  $("#daftarGestur").innerHTML = konfig.gestur.map((g) => {
    const a = g.derajat === null ? null : konfig.akor[konfig.pengaturan.kunci][g.derajat];
    return `<li>${g.teks}${a ? `: ${a.romawi}` : ""}</li>`;
  }).join("");
}

function bukaPanel(nama) {
  $$("aside").forEach((a) => { a.hidden = a.id !== nama || !a.hidden; });
  $$("nav button").forEach((b) => b.classList.toggle("aktif", !$("#" + b.dataset.panel).hidden));
  const lihatCitra = !$("#citra").hidden;
  kirim("/api/pengaturan", { panel: lihatCitra });
  const img = $("#gambarPanel");
  if (lihatCitra) img.src = "/panel?" + Date.now();
  else img.removeAttribute("src");
}

function tampilPeringatan(s) {
  const daftar = [];
  if (!tersambung) daftar.push(["bahaya", "Koneksi ke Python terputus. Jalankan lagi: python app.py"]);
  else if (!s.kamera_ok) daftar.push(["bahaya", s.pesan_kamera]);
  else {
    if (!s.model_ok) daftar.push(["bahaya", s.pesan_model || "Model deteksi tangan belum siap."]);
    s.peringatan.forEach((p) => daftar.push(["", p]));
    if (s.model_ok && s.tangan.jumlah === 0) daftar.push(["info", "Tangan tidak terdeteksi"]);
  }
  const html = daftar.map(([k, t]) => `<div class="${k}"></div>`).join("");
  const wadah = $("#peringatan");
  const tanda = JSON.stringify(daftar);
  if (wadah.dataset.tanda === tanda) return;
  wadah.dataset.tanda = tanda;
  wadah.innerHTML = html;
  [...wadah.children].forEach((el, i) => { el.textContent = daftar[i][1]; });
}

function latihan(gesturKini) {
  const pola = LAGU[$("#lagu").value];
  const bar = $("#latihanBar");
  bar.hidden = !pola;
  $$("#kartu button").forEach((b) => b.classList.remove("target"));
  if (!pola) return;
  if (gesturKini !== gesturLalu && gesturKini === pola[posisiLagu % pola.length]) posisiLagu++;
  gesturLalu = gesturKini;
  const target = pola[posisiLagu % pola.length];
  bar.textContent = `Berikutnya: ${teksGestur(target)} · langkah ${posisiLagu % pola.length + 1}/${pola.length} · selesai ${Math.floor(posisiLagu / pola.length)}x`;
  const kartu = $(`#kartu button[data-gestur="${target}"]`);
  if (kartu) kartu.classList.add("target");
}

function perbarui(s) {
  status = s;
  tampilPeringatan(s);
  $("#tengah").hidden = !s.kamera_ok;
  const a = s.akor;
  const warna = a ? WARNA[a.derajat] : WARNA[0];
  document.documentElement.style.setProperty("--aksen", warna);

  const romawi = $("#romawi");
  romawi.classList.toggle("jeda", !a);
  const isi = a ? a.romawi : "";
  if (romawi.dataset.isi !== isi) {
    romawi.dataset.isi = isi;
    romawi.innerHTML = a ? "" : "<i></i><i></i>";
    if (a) romawi.textContent = a.romawi;
  }
  $("#namaAkor").textContent = a ? `${a.nada} ${a.jenis}` : "Diam";
  $$("#kartu button").forEach((b) => b.classList.toggle("aktif", !!a && b.dataset.gestur === s.gestur));

  const t = s.tangan;
  $("#chipJari").textContent = `Kiri ${t.kiri ? t.kiri.jumlah : 0} · Kanan ${t.kanan ? t.kanan.jumlah : 0} · Total ${t.total_jari}/10 jari`;
  $("#chipGaya").textContent = `${s.nama_gaya} · Volume ${Math.round(s.volume * 100)}%`;
  const c = s.cahaya;
  $("#chipCahaya").textContent = c
    ? `Cahaya ${c.asli} → ${c.hasil} · ${c.metode.join(" + ") || "tanpa perbaikan"} · ${s.resolusi.join("×")} · ${s.fps} fps`
    : "Kamera tidak aktif";
  $("#angkaCitra").textContent = c
    ? `Asli: kecerahan ${c.asli}, kontras ${c.kontras}. Hasil: kecerahan ${c.hasil}, kontras ${c.kontras_hasil}. Metode otomatis: ${c.metode.join(", ") || "tidak diperlukan"}.`
    : "";
  if (s.resolusi) $("#video").style.objectFit = s.resolusi[0] / s.resolusi[1] < 1.5 && innerWidth / innerHeight > 1.5 ? "contain" : "cover";

  const r = s.rekam;
  $("#infoRekam").textContent = r
    ? (r.hitung_mundur ? `Siapkan tangan... ${r.hitung_mundur}` : `Merekam ${r.jumlah}/${r.total}`)
    : s.pesan_rekam;
  $("#tombolRekam").disabled = !!r;
  $("#tabelData").innerHTML = konfig.gestur.map((g) => `<tr><td>${g.teks}</td><td>${s.data[g.id]} sampel</td></tr>`).join("");

  latihan(s.gestur);
  if (performance.now() > sampaiCoba) {
    synth.volume(s.volume);
    synth.atur(a, s.gaya);
  }
}

function sambungkan() {
  const sumber = new EventSource("/status");
  sumber.onmessage = (e) => {
    if (!tersambung) { tersambung = true; $("#video").src = "/video?" + Date.now(); }
    perbarui(JSON.parse(e.data));
  };
  sumber.onerror = () => {
    tersambung = false;
    synth.atur(null, 1);
    if (status) tampilPeringatan(status);
  };
}

function gambarGelombang() {
  const k = $("#gelombang"), g = k.getContext("2d");
  if (k.width !== k.clientWidth) { k.width = k.clientWidth; k.height = k.clientHeight; }
  g.clearRect(0, 0, k.width, k.height);
  let data = null, keras = 0;
  if (synth.analiser) {
    data = new Float32Array(synth.analiser.fftSize);
    synth.analiser.getFloatTimeDomainData(data);
    keras = Math.sqrt(data.reduce((j, v) => j + v * v, 0) / data.length);
  }
  g.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--aksen");
  g.lineWidth = 2;
  g.beginPath();
  for (let x = 0; x <= k.width; x += 3) {
    const v = data ? data[Math.floor(x / k.width * (data.length - 1))] : 0;
    const y = k.height / 2 - Math.max(-1, Math.min(1, v * 1.8)) * k.height / 2;
    x ? g.lineTo(x, y) : g.moveTo(x, y);
  }
  g.stroke();
  $$("#meter i").forEach((el, i) => el.classList.toggle("nyala", keras * 40 > i));
  requestAnimationFrame(gambarGelombang);
}

async function awal() {
  $("#meter").innerHTML = "<i></i>".repeat(9);
  try {
    konfig = await (await fetch("/api/konfigurasi")).json();
  } catch {
    setTimeout(awal, 1500);
    return;
  }
  buatKartu();
  isiFormulir();
  $$("nav button").forEach((b) => { b.onclick = () => bukaPanel(b.dataset.panel); });
  $("#instrumen").onchange = (e) => { synth.instrumen = e.target.value; };
  $("#tempo").oninput = (e) => { synth.tempo = +e.target.value; $("#oTempo").textContent = e.target.value; };
  $("#lagu").onchange = () => { posisiLagu = 0; };
  $("#tombolRekam").onclick = () => kirim("/api/rekam", { label: $("#labelRekam").value });
  $("#hapusSatu").onclick = () => {
    const label = $("#labelRekam").value;
    if (confirm(`Hapus data "${teksGestur(label)}"?`)) kirim("/api/hapus", { label });
  };
  $("#hapusSemua").onclick = () => { if (confirm("Hapus semua data gestur?")) kirim("/api/hapus", { label: "SEMUA" }); };
  $("#tombolMulai").onclick = async () => {
    try { await synth.nyalakan(); } catch (e) { console.warn("Suara tidak bisa dinyalakan", e); }
    $("#mulai").hidden = true;
  };
  sambungkan();
  gambarGelombang();
}

awal();
