# Genera los flujos de la P4 (los mismos para el Fog y el Cloudlet) a partir de los de la P3.
# Uso, desde la carpeta del repositorio:
#   python3 "P4_Fog (Manuel, Pablo y Mario)/node-red/generador/gen_p4.py" "P3_Cloudlet (Manuel, Pablo y Mario)/node-red/datos_nodered/flows.json" "P4_Fog (Manuel, Pablo y Mario)/node-red/datos_nodered/flows.json"
import json, copy, sys, os
AQUI = os.path.dirname(os.path.abspath(__file__))
src, dst = sys.argv[1], sys.argv[2]
f = json.load(open(src))
byid = {n['id']: n for n in f}
def N(i): return byid[i]
def add(n): f.append(n); byid[n['id']] = n

# --- Variables de entorno globales: la API key y el rol salen del entorno de cada máquina
glob = [n for n in f if n['type'] == 'global-config'][0]
glob['env'] = [e for e in glob['env'] if e['name'] != 'OPENWEATHER_API_KEY']

# --- Pestaña nueva: coordinación entre el Fog y el Cloudlet
T = 'coo_tab'
add({"id": T, "type": "tab", "label": "Fog y Cloudlet", "disabled": False,
     "info": "Práctica 4. El Fog (Raspberry) y el Cloudlet (portátil) tienen estos mismos flujos.\n\n"
             "El rol de cada uno sale de la variable de entorno ROL (fog o cloudlet). Los dos procesan "
             "todo lo que llega por el puente MQTT, así que tienen el mismo estado, pero solo publica el "
             "activo: el Fog siempre; el Cloudlet solo mientras no ve al Fog trabajando (puente caído, napiot26fog/estado "
             "distinto de 1, o sin latido del Node-RED del Fog en nube/activo durante 5 s).",
     "env": []})
brk = copy.deepcopy(N('esp_broker')); brk['id'] = 'coo_broker'; brk['name'] = 'MQTT coordinación'; add(brk)
add({"id": "coo_c1", "type": "comment", "z": T, "name": "Quién publica: el Fog siempre; el Cloudlet solo mientras no ve al Fog trabajando", "x": 330, "y": 40, "wires": []})
add({"id": "coo_inj_arranque", "type": "inject", "z": T, "name": "Arranque", "props": [{"p": "origen", "v": "arranque", "vt": "str"}],
     "repeat": "", "crontab": "", "once": True, "onceDelay": "0.1", "topic": "", "x": 120, "y": 100, "wires": [["coo_fn_conectar", "coo_fn_rol"]]})
add({"id": "coo_inj_espera", "type": "inject", "z": T, "name": "A los 5 s", "props": [{"p": "origen", "v": "sin_noticias", "vt": "str"}],
     "repeat": "", "crontab": "", "once": True, "onceDelay": "5", "topic": "", "x": 120, "y": 180, "wires": [["coo_fn_rol"]]})
add({"id": "coo_fn_conectar", "type": "function", "z": T, "name": "Conectar y suscribir", "outputs": 1, "x": 330, "y": 100,
     "func": "// Escucha el estado del puente MQTT del Fog (lo publica su Mosquitto, retenido)\n"
             "node.send({ action: \"connect\", broker: {\n    broker: env.get(\"MQTT_BROKER\"), port: Number(env.get(\"MQTT_PORT\")),\n"
             "    clientid: \"\", cleansession: true, force: true\n} });\n"
             "node.send({ action: \"subscribe\", topic: [{ topic: \"napiot26fog/estado\", qos: 1 }, { topic: env.get(\"TOPIC_PREFIX\") + \"/nube/activo\", qos: 0 }] });\n"
             "node.status({ fill: \"blue\", shape: \"ring\", text: \"napiot26fog/estado y nube/activo\" });\nreturn null;",
     "wires": [["coo_mqtt_in"]]})
add({"id": "coo_mqtt_in", "type": "mqtt in", "z": T, "name": "Estado del Fog", "topic": "", "qos": "1", "datatype": "utf8",
     "broker": "coo_broker", "nl": False, "rap": True, "rh": 0, "inputs": 1, "x": 540, "y": 100, "wires": [["coo_fn_rol"]]})
add({"id": "coo_inj_latido", "type": "inject", "z": T, "name": "Cada 2 s", "props": [{"p": "origen", "v": "latido", "vt": "str"}],
     "repeat": "2", "crontab": "", "once": True, "onceDelay": "1", "topic": "", "x": 120, "y": 260, "wires": [["coo_fn_rol"]]})
add({"id": "coo_mqtt_out", "type": "mqtt out", "z": T, "name": "Latido del Fog", "topic": "", "qos": "", "retain": "",
     "broker": "coo_broker", "x": 820, "y": 300, "wires": []})
add({"id": "coo_fn_rol", "type": "function", "z": T, "name": "Rol de este Node-RED", "outputs": 4, "x": 560, "y": 180,
     "outputLabels": ["texto: este Node-RED", "texto: dispositivo Fog", "cambios de rol", "latido (MQTT)"],
     "func": open(os.path.join(AQUI, 'rol.js')).read(),
     "wires": [["coo_ui_rol"], ["coo_ui_fog"], ["coo_dbg"], ["coo_mqtt_out"]]})
add({"id": "coo_status", "type": "status", "z": T, "name": "Conexión con el broker", "scope": ["coo_mqtt_in"], "x": 330, "y": 240, "wires": [["coo_fn_rol"]]})
add({"id": "coo_dbg", "type": "debug", "z": T, "name": "Cambios de rol", "active": True, "tosidebar": True, "console": True,
     "tostatus": False, "complete": "payload", "targetType": "msg", "statusVal": "", "statusType": "auto", "x": 820, "y": 240, "wires": []})
g = copy.deepcopy(N('esp_ui_g_parada')); g.update({"id": "coo_ui_g", "name": "Fog y Cloudlet", "order": 1}); add(g)
for gid in [n['id'] for n in f if n['type'] == 'ui-group' and n['id'] != 'coo_ui_g']:
    N(gid)['order'] = int(N(gid).get('order', 1)) + 1
for i, (nid, label, y) in enumerate([("coo_ui_rol", "Este Node-RED", 160), ("coo_ui_fog", "Dispositivo Fog", 200)]):
    t = copy.deepcopy(N('esp_ui_par_conexion')); t.update({"id": nid, "z": T, "group": "coo_ui_g", "order": i + 1, "name": label, "label": label, "x": 820, "y": y, "wires": []}); add(t)

# --- Filtro "solo publica si es el activo"
FILTRO = ("// Solo publica el Node-RED activo (ver la pestaña Fog y Cloudlet). El otro procesa lo mismo\n"
          "// para tener el mismo estado, pero no manda nada.\n"
          "if (global.get(\"activo\") === false) {\n"
          "    node.status({ fill: \"grey\", shape: \"ring\", text: \"en reserva: no publica\" });\n    return null;\n}\n"
          "node.status({ fill: \"green\", shape: \"dot\", text: \"activo: publica\" });\nreturn msg;")
def filtro(nid, z, x, y, destino):
    add({"id": nid, "type": "function", "z": z, "name": "¿Este Node-RED es el activo?", "func": FILTRO, "outputs": 1, "x": x, "y": y, "wires": [[destino]]})

# Nube: gestor -> filtro -> MQTT
ges = N('nub_fn_gestor')
ges['wires'][0] = ['nub_fn_activo' if w == 'nub_mqtt_out' else w for w in ges['wires'][0]]
out = N('nub_mqtt_out'); filtro('nub_fn_activo', ges['z'], out['x'], out['y'], 'nub_mqtt_out'); out['x'] += 260
# ESP32: Open Weather Map -> filtro -> MQTT
tie = N('esp_fn_tiempo')
tie['wires'][0] = ['esp_fn_activo' if w == 'esp_mqtt_out' else w for w in tie['wires'][0]]
filtro('esp_fn_activo', tie['z'], tie['x'] + 250, tie['y'] + 40, 'esp_mqtt_out')

# --- Escenario de horarios repartido por MQTT (retenido), para que los dos lo carguen igual
hor = N('nub_fn_horarios')
a = 'if (msg.payload === "limpiar") return { origen: "limpiar" };   // botón del panel'
assert a in hor['func']
hor['func'] = hor['func'].replace(a, '// El escenario se publica en MQTT (retenido) con la hora de carga: así lo cargan igual\n'
    '// el Fog y el Cloudlet, y se recupera si Node-RED se reinicia.\n'
    'const TEMA = `${env.get("TOPIC_PREFIX")}/nube/escenario`;\n'
    'if (msg.payload === "limpiar") return { topic: TEMA, payload: { accion: "limpiar", t0: Date.now() }, retain: true, qos: 1 };   // botón del panel')
a = 'return { origen: "escenario", payload: e };'
assert a in hor['func']
hor['func'] = hor['func'].replace(a, 'return { topic: TEMA, payload: { accion: "cargar", escenario: e, t0: Date.now() }, retain: true, qos: 1 };')
hor['wires'] = [['nub_mqtt_out']]   # el operador puede cargarlo desde cualquiera de los dos dashboards
con = N('nub_fn_conectar')
a = 'const temas = ["parada/+/solicitud", "parada/+/deteccion", "autobus/+/evento"];'
assert a in con['func']
con['func'] = con['func'].replace(a, 'const temas = ["parada/+/solicitud", "parada/+/deteccion", "autobus/+/evento", "nube/escenario"];')
a = 'if (msg.origen === "arranque") {\n    traza('
assert a in ges['func']
ges['func'] = ges['func'].replace(a, '''// Escenario recibido por MQTT (lo publica el nodo Horarios de cualquiera de los dos Node-RED)
if (msg.topic === `${P}/nube/escenario`) {
    const m = msg.payload;
    if (m && m.accion === "cargar" && m.escenario) { msg.origen = "escenario"; msg.payload = m.escenario; }
    else if (m && m.accion === "limpiar") msg.origen = "limpiar";
    else return null;
    msg.t0 = m.t0;
}

if (msg.origen === "arranque") {
    traza(''', 1)
a = '    st.t0 = ahora;\n    st.ultimoProximos = 0;'
assert a in ges['func']
ges['func'] = ges['func'].replace(a, '    st.t0 = Number(msg.t0) || ahora;   // misma hora de inicio en el Fog y en el Cloudlet\n    st.ultimoProximos = 0;')

a = 'const temas = ["parada/+/solicitud", "parada/+/deteccion", "autobus/+/evento", "nube/escenario"];'
assert a in con['func']
con['func'] = con['func'].replace(a, 'const temas = ["parada/+/solicitud", "parada/+/deteccion", "autobus/+/evento", "nube/escenario", "nube/solicitudes"];')
a = '// Escenario recibido por MQTT'
assert a in ges['func']
ges['func'] = ges['func'].replace(a, """// Estado de las solicitudes que publica el Node-RED activo (retenido). Si viene del otro
// (Fog o Cloudlet), se adopta: así el que vuelve del fallo sigue donde lo dejó el otro.
if (msg.topic === `${P}/nube/solicitudes`) {
    const m = msg.payload;
    // Solo si es más reciente que el propio: el broker de la Raspberry recupera de disco
    // retenidos viejos al volver de una caída, y esos no deben pisar el estado bueno
    if (m && typeof m === "object" && m.de && m.de !== global.get("rol") && m.solicitudes && Number(m.ts) > (st.tsSolicitudes || 0)) {
        st.solicitudes = m.solicitudes;
        st.tsSolicitudes = Number(m.ts);
        context.set("solicitudesPublicadas", JSON.stringify(m.solicitudes));
        flow.set("nube", st);
        traza(`Estado de solicitudes adoptado del ${m.de}: ${Object.keys(m.solicitudes).length} activas`);
    }
    return [mqtt, trazas, null, null];
}

// Escenario recibido por MQTT""", 1)
a = '} else if (msg.origen === "tick") {\n    if (st.escenario) {'
assert a in ges['func']
ges['func'] = ges['func'].replace(a, """} else if (msg.origen === "tick") {
    // Al pasar a activo: se vuelven a publicar los retenidos con el estado real, para tapar
    // los que el broker de la Raspberry recupera de disco al volver de una caída
    const reafirmarEn = global.get("reafirmarEn");
    if (reafirmarEn && ahora >= reafirmarEn && global.get("activo") !== false) {
        global.set("reafirmarEn", null);
        context.set("solicitudesPublicadas", null);   // y se vuelve a publicar el estado de las solicitudes
        const buses = new Set(st.escenario ? st.escenario.pasos.map(p => p.bus) : []);
        Object.values(st.solicitudes).forEach(s => buses.add(s.bus));
        buses.forEach(b => {
            const s = Object.values(st.solicitudes).find(x => x.bus === b);
            pub(`autobus/${b}/asistencia`, s ? { solicitud: s.id, parada: s.parada, linea: s.linea, asistencia: s.asistencia } : "", true);
        });
        paradas().forEach(publicarProximos);
        traza(`Activo: retenidos reafirmados (${buses.size} autobuses)`);
    }
    if (st.escenario) {""", 1)
a = 'flow.set("nube", st);\n\n// Estado del nodo'
assert a in ges['func']
ges['func'] = ges['func'].replace(a, """flow.set("nube", st);

// Si han cambiado las solicitudes, se publica el estado (retenido) para el otro Node-RED
const resumen = JSON.stringify(st.solicitudes);
if (resumen !== context.get("solicitudesPublicadas")) {
    context.set("solicitudesPublicadas", resumen);
    st.tsSolicitudes = ahora;
    flow.set("nube", st);
    pub("nube/solicitudes", { de: global.get("rol"), ts: ahora, solicitudes: st.solicitudes }, true);
}

// Estado del nodo""", 1)

# --- ESP32: estado con el broker de cada placa, Debug también al log del sistema
N('esp_fn_estado')['func'] = open(os.path.join(AQUI, 'estado_p4.js')).read()
N('esp_dbg_datos')['console'] = True
N('esp_ui_g_bus')['name'] = 'Nodo Autobús AUT312 (ESP32)'
N('esp_ui_g_control')['name'] = 'Control de actuadores'

json.dump(f, open(dst, 'w'), indent=4, ensure_ascii=False)
ids = {n['id'] for n in f}
for n in f:
    for ws in n.get('wires', []):
        for w in ws: assert w in ids, (n['id'], w)
    for k in ('group', 'page', 'ui', 'theme', 'z'):
        if n.get(k): assert n[k] in ids, (n['id'], k)
    if n['type'] in ('mqtt in', 'mqtt out'): assert n['broker'] in ids
print(len(f), 'nodos, referencias OK')

# --- Panel: también escucha el estado compartido de las solicitudes (P4) ---
f = json.load(open(sys.argv[2]))
N2 = {n['id']: n for n in f}
c = N2['pan_fn_conectar']
a = '`${P}/autobus/+/evento`\n].map'
assert a in c['func']
c['func'] = c['func'].replace(a, '`${P}/autobus/+/evento`, `${P}/nube/solicitudes`\n].map')
m = N2['pan_fn_modelo']
a = '    } else if (clase === "autobus") {'
assert m['func'].count(a) == 1
m['func'] = m['func'].replace(a, '''    } else if (clase === "nube" && id === "solicitudes" && obj && p.solicitudes) {
        // P4: estado de las solicitudes que publica el Node-RED activo (retenido). Si este
        // Node-RED estuvo sin broker cuando se cerró la solicitud, no oyó el aviso: se corrige aquí.
        const activa = p.solicitudes[ID];
        if (st.solicitud && (!activa || activa.id !== st.solicitud.id)) {
            st.aviso = `Solicitud de la línea ${st.solicitud.linea} cerrada`;
            st.solicitud = null;
        }
        if (activa && !st.solicitud) st.solicitud = { id: activa.id, linea: activa.linea, estado: activa.estado === "en_parada" ? "en parada" : "asignada", pulsador: false };
''' + a, 1)
json.dump(f, open(sys.argv[2], 'w'), ensure_ascii=False, indent=4)
print("Panel: escucha nube/solicitudes")
