/* Synthesizer dengan Web Audio API: meniru alat musik tanpa berkas suara. */
const frekuensi = (midi) => 440 * Math.pow(2, (midi - 69) / 12);

class Synth {
  constructor() {
    this.ctx = null;
    this.instrumen = "piano";
    this.tempo = 96;
    this.gaya = 1;
    this.akor = null;
    this.suaraTahan = [];
    this.petik = new Map();
    this.langkah = 0;
    this.berikutnya = 0;
    this.pewaktu = null;
  }

  async nyalakan() {
    if (!this.ctx) {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      this.ctx = ctx;
      this.utama = ctx.createGain();
      this.utama.gain.value = 0.7;
      const kompresor = ctx.createDynamicsCompressor();
      this.analiser = ctx.createAnalyser();
      this.analiser.fftSize = 2048;
      this.masuk = ctx.createGain();
      this.masuk.gain.value = 2.4;
      const gema = ctx.createConvolver();
      gema.buffer = this.buatGema(1.8);
      const kirimGema = ctx.createGain();
      kirimGema.gain.value = 0.22;
      this.masuk.connect(this.utama);
      this.masuk.connect(kirimGema).connect(gema).connect(this.utama);
      this.utama.connect(kompresor).connect(this.analiser).connect(ctx.destination);
      this.pewaktu = setInterval(() => this.jadwalkan(), 25);
    }
    await this.ctx.resume();
  }

  buatGema(detik) {
    const panjang = Math.floor(this.ctx.sampleRate * detik);
    const buf = this.ctx.createBuffer(2, panjang, this.ctx.sampleRate);
    for (let k = 0; k < 2; k++) {
      const d = buf.getChannelData(k);
      for (let i = 0; i < panjang; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / panjang, 3);
    }
    return buf;
  }

  /* Gitar petik dengan algoritma Karplus-Strong. */
  bufferPetik(midi) {
    if (!this.petik.has(midi)) {
      const laju = this.ctx.sampleRate;
      const periode = Math.round(laju / frekuensi(midi));
      const buf = this.ctx.createBuffer(1, laju * 2.5, laju);
      const d = buf.getChannelData(0);
      for (let i = 0; i < periode; i++) d[i] = Math.random() * 2 - 1;
      for (let i = periode; i < d.length; i++) {
        d[i] = 0.498 * (d[i - periode] + d[i - periode + 1]);
      }
      this.petik.set(midi, buf);
    }
    return this.petik.get(midi);
  }

  /* Mainkan satu nada. lama = null berarti ditahan sampai stop() dipanggil. */
  nada(midi, waktu, lama = null, kuat = 0.18) {
    const ctx = this.ctx, f = frekuensi(midi);
    const amp = ctx.createGain();
    amp.connect(this.masuk);
    const sumber = [];
    const osil = (jenis, frek, besar, tujuan = amp, detune = 0) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = jenis; o.frequency.value = frek; o.detune.value = detune; g.gain.value = besar;
      o.connect(g).connect(tujuan); o.start(waktu); sumber.push(o);
      return o;
    };
    const vibrato = (daftar, dalam) => {
      const lfo = ctx.createOscillator(), g = ctx.createGain();
      lfo.frequency.value = 5.2; g.gain.setValueAtTime(0, waktu);
      g.gain.linearRampToValueAtTime(dalam, waktu + 0.5);
      lfo.connect(g); daftar.forEach((o) => g.connect(o.detune)); lfo.start(waktu); sumber.push(lfo);
    };
    let serang = 0.01, lepas = 0.25;
    amp.gain.setValueAtTime(0, waktu);

    if (this.instrumen === "piano") {
      serang = 0.006;
      [1, 0.45, 0.2, 0.1, 0.05].forEach((b, i) => {
        const g = ctx.createGain();
        g.connect(amp);
        g.gain.setValueAtTime(1, waktu);
        g.gain.exponentialRampToValueAtTime(0.02, waktu + 2.6 / (i + 1));
        osil(i ? "sine" : "triangle", f * (i + 1) * (1 + 0.0004 * i * i), b, g);
      });
      amp.gain.linearRampToValueAtTime(kuat * 1.2, waktu + serang);
      amp.gain.setTargetAtTime(kuat * 0.25, waktu + serang, 0.9);
    } else if (this.instrumen === "organ") {
      serang = 0.03; lepas = 0.12;
      [[0.5, 0.35], [1, 0.6], [2, 0.35], [3, 0.18], [4, 0.12]].forEach(([h, b]) => osil("sine", f * h, b));
      amp.gain.linearRampToValueAtTime(kuat * 0.8, waktu + serang);
    } else if (this.instrumen === "seruling") {
      serang = 0.09; lepas = 0.18;
      const o = [osil("sine", f * 2, 0.9), osil("triangle", f * 4, 0.06)];
      vibrato(o, 14);
      const desis = ctx.createBufferSource(), saring = ctx.createBiquadFilter(), g = ctx.createGain();
      desis.buffer = this.buatGema(0.5); desis.loop = true;
      saring.type = "bandpass"; saring.frequency.value = f * 2; saring.Q.value = 6; g.gain.value = 0.12;
      desis.connect(saring).connect(g).connect(amp); desis.start(waktu); sumber.push(desis);
      amp.gain.linearRampToValueAtTime(kuat, waktu + serang);
    } else if (this.instrumen === "gesek") {
      serang = 0.22; lepas = 0.4;
      const saring = ctx.createBiquadFilter();
      saring.type = "lowpass"; saring.frequency.value = 2200; saring.connect(amp);
      vibrato([-9, 0, 9].map((d) => osil("sawtooth", f, 0.28, saring, d)), 10);
      amp.gain.linearRampToValueAtTime(kuat * 1.5, waktu + serang);
    } else {
      serang = 0.003;
      const s = ctx.createBufferSource();
      s.buffer = this.bufferPetik(midi); s.connect(amp); s.start(waktu); sumber.push(s);
      amp.gain.linearRampToValueAtTime(kuat * 1.8, waktu + serang);
    }

    let selesai = false;
    const stop = (kapan) => {
      if (selesai) return;
      selesai = true;
      const t = Math.max(kapan, waktu + serang);
      if (amp.gain.cancelAndHoldAtTime) amp.gain.cancelAndHoldAtTime(t);
      else amp.gain.cancelScheduledValues(t);
      amp.gain.setTargetAtTime(0, t, lepas / 3);
      sumber.forEach((s) => s.stop(t + lepas * 2));
      sumber[sumber.length - 1].onended = () => amp.disconnect();
    };
    if (lama !== null) stop(waktu + lama);
    return { stop };
  }

  volume(v) {
    if (this.ctx) this.utama.gain.setTargetAtTime(v, this.ctx.currentTime, 0.06);
  }

  lepasTahan() {
    this.suaraTahan.forEach((s) => s.stop(this.ctx.currentTime));
    this.suaraTahan = [];
  }

  /* Dipanggil setiap status baru; suara hanya diganti jika ada perubahan. */
  atur(akor, gaya) {
    if (!this.ctx) return;
    const kunci = akor ? `${akor.midi.join(",")}|${gaya}|${this.instrumen}` : "";
    if (kunci === this.kunciKini) return;
    this.kunciKini = kunci;
    this.akor = akor;
    this.gaya = gaya;
    this.lepasTahan();
    this.langkah = 0;
    this.berikutnya = this.ctx.currentTime + 0.02;
  }

  jadwalkan() {
    if (!this.akor || this.ctx.state !== "running") return;
    const kini = this.ctx.currentTime;
    if (this.berikutnya < kini - 0.2) this.berikutnya = kini;
    const delapan = 30 / this.tempo;
    const [a, b, c] = this.akor.midi;
    const tangga = [a, b, c, a + 12];
    while (this.berikutnya < kini + 0.1) {
      const t = this.berikutnya, i = this.langkah;
      if (this.gaya === 1) {
        const meluruh = this.instrumen === "piano" || this.instrumen === "gitar";
        if (i === 0 || (meluruh && i % 8 === 0)) {
          this.lepasTahan();
          this.suaraTahan = [a - 12, a, b, c].map((m, n) => this.nada(m, t + n * 0.012, null, 0.14));
        }
      } else if (this.gaya === 2 || this.gaya === 3) {
        const pola = this.gaya === 2 ? [0, 1, 2, 3] : [0, 1, 2, 3, 2, 1];
        this.nada(tangga[pola[i % pola.length]], t, delapan * 1.4, 0.2);
        if (i % 8 === 0) this.nada(a - 12, t, delapan * 6, 0.14);
      } else if (this.gaya === 4) {
        if ([1, 0, 1, 1, 0, 1, 1, 1][i % 8]) {
          const urut = i % 2 ? [c, b, a] : [a, b, c];
          urut.forEach((m, n) => this.nada(m, t + n * 0.022, delapan * 0.8, 0.13));
        }
        if (i % 4 === 0) this.nada(a - 12, t, delapan * 2, 0.15);
      } else {
        const melodi = [c, null, b, c, a + 12, null, c, b, a + 12, b + 12, a + 12, null, c, null, b, null];
        const m = melodi[i % melodi.length];
        if (m !== null) this.nada(m + 12, t, delapan * 1.5, 0.15);
        if (i % 2 === 0) this.nada([a - 12, c - 12, b, c - 12][(i / 2) % 4], t, delapan * 1.8, 0.12);
      }
      this.langkah++;
      this.berikutnya += delapan;
    }
  }

  /* Coba suara saat kartu diklik. */
  coba(akor) {
    const t = this.ctx.currentTime + 0.02;
    akor.midi.forEach((m, i) => this.nada(m, t + i * 0.12, 1.2, 0.18));
  }
}
