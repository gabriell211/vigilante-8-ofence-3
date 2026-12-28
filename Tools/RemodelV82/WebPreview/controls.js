const $ = (id) => document.getElementById(id),
  two = (n) => ("0" + n).slice(-2),
  jpg = (value) => "data:image/jpeg;base64," + value;
const labels = ["Aceleração", "Velocidade", "Blindagem", "Evasão"],
  paths = [
    "M3 5l7 7-7 7m9-14 7 7-7 7",
    "M3 18a10 10 0 1 1 18 0M12 14l5-6M4 18h16",
    "M12 2l8 3v6c0 6-5.5 10-8 11-2.5-1-8-5-8-11V5z",
    "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5M9 12h6m-3-3v6",
  ];
const swatches = [
  ["Original", null],
  ["Vermelho", "#ca251c"],
  ["Azul", "#2663c1"],
  ["Âmbar", "#ffa61e"],
  ["Prata", "#d2d7db"],
  ["Grafite", "#343a42"],
];
const choices = {};
let saved = {};
try {
  saved = JSON.parse(localStorage.getItem("v82-garage-v1") || "{}") || {};
} catch {}
let index = Math.max(
    0,
    data.findIndex((c) => c.key === (saved.car || "thunderbolt")),
  ),
  inspect = false,
  viewer,
  serial = 0,
  timer,
  spin = !matchMedia("(prefers-reduced-motion: reduce)").matches;
function msg(s, duration = 3000) {
  clearTimeout(timer);
  $("notice").textContent = s;
  $("notice").hidden = !s;
  if (s && duration)
    timer = setTimeout(() => {
      $("notice").hidden = true;
    }, duration);
}
for (const [j, name] of labels.entries()) {
  const line = document.createElement("div");
  line.className = "metric";
  line.innerHTML =
    '<div class="metricHead"><svg viewBox="0 0 24 24"><path d="' +
    paths[j] +
    '"/></svg>' +
    name +
    '<b class="display score"></b></div><div aria-hidden="true" class="line"><i></i></div>';
  $("metrics").append(line);
}
data.forEach((item, j) => {
  const b = document.createElement("button"),
    img = document.createElement("img"),
    label = document.createElement("b");
  b.className = "pick";
  img.src = jpg(item.photo);
  img.alt = "";
  label.textContent = item.name;
  label.className = "display";
  b.append(img, label);
  b.onclick = () => {
    $("fleet").close();
    choose(j);
  };
  $("cars").append(b);
});
tracks.forEach((t) => $("track").add(new Option(t.name, t.id)));
if (tracks.some((t) => t.id === saved.arena)) $("track").value = saved.arena;
function choose(j) {
  index = (j + data.length) % data.length;
  const d = data[index];
  msg("");
  $("idx").textContent = two(index + 1);
  $("driver").textContent = d.driver;
  $("driver").classList.toggle("long", d.driver.length > 14);
  $("team").textContent = d.team;
  document
    .querySelector(".pilot")
    .style.setProperty(
      "--team",
      d.team == "vigilantes" ? "#68cbff" : d.team == "coyotes" ? "#ff8f54" : "#6cdec5",
    );
  $("helmet").src = jpg(d.helmet);
  $("poster").src = jpg(d.photo);
  $("poster").alt = d.name + " na garagem";
  $("car").textContent = d.name;
  [...$("cars").children].forEach((b, i) => b.setAttribute("aria-current", String(i === index)));
  [...$("metrics").children].forEach((e, i) => {
    e.querySelector(".score").textContent = d.stats[i];
    e.querySelector(".line i").style.width = d.stats[i] / 4 + "%";
  });
  if (inspect) loadCar();
}
function change(n) {
  choose(index + n);
}
function refreshPaint() {
  const i = choices[data[index].key] || 0;
  viewer?.paint(swatches[i][1]);
  document.querySelectorAll(".paint").forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
}
swatches.forEach(([label, hex], i) => {
  const b = document.createElement("button");
  b.className = "paint";
  b.title = label;
  b.setAttribute("aria-label", label);
  b.style.setProperty("--swatch", hex || "conic-gradient(#f04637,#ffc344,#00c566,#3587ff,#f04637)");
  b.onclick = () => {
    choices[data[index].key] = i;
    refreshPaint();
  };
  $("tray").append(b);
});
function setSpin(value) {
  spin = value;
  $("spin").textContent = spin ? "Pausar giro" : "Girar auto";
  viewer?.spin(spin);
}
function mode(on) {
  inspect = on;
  $("poster").hidden = on;
  $("car3d").hidden = !on;
  $("tray").hidden = !on;
  $("hints").hidden = on;
  $("view").querySelector("span").textContent = on ? "Ver foto" : "Inspecionar 3D";
}
function close3D() {
  serial++;
  viewer?.dispose();
  viewer = null;
  mode(false);
  msg("");
}
async function loadCar() {
  const id = ++serial,
    d = data[index];
  msg("Carregando " + d.name + "…", 0);
  try {
    const str = atob(d.model),
      buf = new Uint8Array(str.length);
    for (let i = 0; i < str.length; i++) buf[i] = str.charCodeAt(i);
    const stream = new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"));
    const glb = await new Response(stream).arrayBuffer();
    if (id !== serial) return;
    mode(true);
    if (!viewer) viewer = new Garage3D($("car3d"));
    viewer.load(glb, d.key);
    refreshPaint();
    setSpin(spin);
    msg("");
  } catch (e) {
    if (id !== serial) return;
    close3D();
    msg("Para inspecionar em 3D, abra em um navegador atualizado com WebGL 2.");
    console.warn(String(e));
  }
}
$("view").onclick = () => {
  if (inspect) {
    close3D();
    return;
  }
  inspect = true;
  loadCar();
};
$("spin").onclick = () => setSpin(!spin);
$("prev").onclick = () => change(-1);
$("next").onclick = () => change(1);
$("roster").onclick = () => {
  $("fleet").showModal();
  $("cars").children[index].focus();
};
$("select").onclick = () => {
  $("info").textContent =
    data[index].name +
    "  /  " +
    data[index].driver +
    ". Esta prévia guarda a escolha no navegador e termina antes da partida.";
  $("arenaModal").showModal();
};
$("remember").onclick = () => {
  const item = data[index];
  let verb = "Seleção salva";
  try {
    localStorage.setItem("v82-garage-v1", JSON.stringify({ car: item.key, arena: $("track").value }));
  } catch {
    verb = "Selecionado";
  }
  $("arenaModal").close();
  msg(verb + " · " + item.name + " / " + $("track").selectedOptions[0].textContent);
};
document.querySelectorAll("dialog").forEach((d) => {
  d.querySelector(".close").onclick = () => d.close();
  d.addEventListener("click", (e) => {
    if (e.target !== d) return;
    const box = d.getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
      d.close();
  });
});
document.addEventListener("keydown", (e) => {
  if (document.querySelector("dialog[open]") || e.altKey || e.metaKey || e.ctrlKey) return;
  if (["ArrowLeft", "ArrowRight", "q", "e"].includes(e.key)) {
    e.preventDefault();
    change(e.key === "ArrowLeft" || e.key === "q" ? -1 : 1);
  }
  if (e.key === "Escape" && inspect) close3D();
  if (e.key === "Enter" && e.target === document.body) $("select").click();
  if (e.key === "3") $("view").click();
  if (e.key === "f") $("roster").click();
});
let x = null;
$("poster").onpointerdown = (e) => {
  x = e.clientX;
  $("poster").setPointerCapture(e.pointerId);
};
$("poster").onpointerup = (e) => {
  if (x !== null && Math.abs(e.clientX - x) > 42) change(e.clientX < x ? 1 : -1);
  x = null;
};
$("car3d").onpointerdown = (e) => {
  x = e.clientX;
  $("car3d").setPointerCapture(e.pointerId);
  setSpin(false);
};
$("car3d").onpointermove = (e) => {
  if (x === null || !$("car3d").hasPointerCapture(e.pointerId)) return;
  viewer?.turn(0.6 * (e.clientX - x));
  x = e.clientX;
};
$("car3d").onlostpointercapture = $("poster").onlostpointercapture = () => {
  x = null;
};
choose(index);
