// Decide si este Node-RED es el activo (el que publica) o está en reserva.
//   ROL=fog      -> activo mientras esté conectado a su broker.
//   ROL=cloudlet -> a partir de los 5 s de arrancar, activo si está conectado a su broker
//                   y no ve al Fog trabajando: el puente caído (napiot26fog/estado distinto
//                   de "1") o sin latido del Node-RED del Fog en los últimos 5 s.
//                   Así el Cloudlet no suelta el control hasta que el Node-RED del Fog
//                   ha vuelto de verdad, y también lo coge si solo se cae el Node-RED del Fog.
// Un Node-RED sin broker nunca es el activo: así no acumula mensajes que soltaría al volver.
// Al pasar a activo pide al gestor que vuelva a publicar el estado real (retenidos).
// Salidas: 1 texto "Este Node-RED", 2 texto "Dispositivo Fog", 3 cambios de rol (Debug), 4 latido (MQTT).
const rol = String(env.get("ROL") || "cloudlet").toLowerCase() === "fog" ? "fog" : "cloudlet";
let fog = context.get("fog");                       // "1", "0", "sin_noticias" o undefined
let conectado = context.get("conectado") || false;  // conexión con el broker propio
let arrancado = context.get("arrancado") || false;  // han pasado los 5 s de arranque
let latido = context.get("latido") || 0;            // último latido del Node-RED del Fog
const ahora = Date.now();
if (msg.origen === "latido") {                      // inject cada 2 s: se reevalúa
} else if (msg.topic && msg.topic.endsWith("/nube/activo")) {
    if (msg.payload === "fog") latido = ahora;
} else if (msg.status) {                                   // nodo status del MQTT in
    const t = String(msg.status.text || "");
    conectado = /connected/.test(t) && !/disconnected|connecting/.test(t);
} else if (msg.topic === "napiot26fog/estado") fog = String(msg.payload);
else if (msg.origen === "sin_noticias") { arrancado = true; if (fog === undefined) fog = "sin_noticias"; }
context.set("fog", fog);
context.set("conectado", conectado);
context.set("arrancado", arrancado);
context.set("latido", latido);
const fogTrabajando = fog === "1" && ahora - latido < 5000;

let activo;
if (!conectado) activo = false;
else if (rol === "fog") activo = true;
else activo = arrancado && !fogTrabajando;

const antes = global.get("activo");
global.set("activo", activo);
global.set("rol", rol);
if (activo && antes !== true) global.set("reafirmarEn", Date.now() + 2000);   // lo hace el gestor en su tick

const nombre = rol === "fog" ? "Fog (Raspberry Pi)" : "Cloudlet (portátil)";
const textoRol = `${nombre}: ${activo ? "ACTIVO, publica" : conectado ? "en reserva" : "sin conexión con su broker"}`;
const textoFog = fogTrabajando ? "levantado y trabajando (puente conectado, latido de su Node-RED)"
               : fog === "1" ? "puente conectado, pero sin latido de su Node-RED"
               : fog === "0" ? "caído o sin puente con el Cloudlet"
               : fog === "sin_noticias" ? "sin noticias del Fog" : "esperando su estado...";
node.status({ fill: activo ? "green" : "grey", shape: activo ? "dot" : "ring", text: textoRol });
const cambio = antes !== activo ? { payload: `${textoRol} (Fog: ${textoFog})` } : null;
// Latido: el Node-RED del Fog avisa cada 2 s de que está activo (salida 4, al MQTT)
const salLatido = msg.origen === "latido" && rol === "fog" && activo ? { topic: `${env.get("TOPIC_PREFIX")}/nube/activo`, payload: "fog", qos: 0, retain: false } : null;
const previo = context.get("textos") || {};
context.set("textos", { rol: textoRol, fog: textoFog });
return [previo.rol !== textoRol ? { payload: textoRol } : null, previo.fog !== textoFog ? { payload: textoFog } : null, cambio, salLatido];
