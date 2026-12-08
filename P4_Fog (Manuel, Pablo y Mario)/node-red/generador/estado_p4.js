// Reparte lo que publican los ESP32 a los textos del dashboard.
// Salidas: 1-4 parada, 5-7 autobús (ver etiquetas de las salidas).
const P = env.get("TOPIC_PREFIX");
const [clase, , tema] = msg.topic.slice(P.length + 1).split("/");   // [parada|autobus, id, tema]
const p = msg.payload;
const out = new Array(7).fill(null);
const conexion = v => v === "online" ? "conectado" : "DESCONECTADO";
// La telemetría dice a qué broker está conectada la placa (práctica 4): "fog" o "cloudlet"
const via = t => `conectado vía ${t.broker === "fog" ? "Fog (Raspberry Pi)" : t.broker === "cloudlet" ? "Cloudlet (portátil)" : t.broker}`;

if (clase === "parada") {
    if (tema === "conexion") out[0] = { payload: conexion(String(p)) };
    else if (tema === "telemetria" && p && typeof p === "object") {
        if (p.broker) out[0] = { payload: via(p) };
        out[1] = { payload: `${p.distancia_cm} cm${p.vehiculo ? " (vehículo detenido)" : ""}` };
        out[2] = { payload: `${p.usuario ? "usuario " + p.usuario : "sin usuario"}${p.solicitud ? " | solicitud " + p.solicitud : ""}` };
    } else if (tema === "altavoz" && p && p.texto) out[3] = { payload: p.texto };
} else if (clase === "autobus") {
    if (tema === "conexion") out[4] = { payload: conexion(String(p)) };
    else if (tema === "telemetria" && p && typeof p === "object") {
        if (p.broker) out[4] = { payload: via(p) };
        const l = Array.isArray(p.lcd) ? p.lcd : ["", ""];
        out[5] = { payload: `[${(l[0] || "").padEnd(8)}][${(l[1] || "").padEnd(8)}]` };
        out[6] = { payload: `zumbador ${p.zumbador ? "SONANDO" : "apagado"} | rampa ${p.rampa_grados} grados` };
    }
}
return out;
