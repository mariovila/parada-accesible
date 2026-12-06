# Práctica 3: del Cloud al Edge con un Cloudlet

El broker MQTT y Node-RED dejan de estar en la nube (`test.mosquitto.org` y GitHub Codespaces) y pasan a un portátil de la red local, que hace de **Cloudlet**. Las dos ESP32-S3 de la práctica 2 se conectan a ese broker privado.

| Qué | Dónde |
|---|---|
| Configuración del broker Mosquitto | [`mosquitto/mosquitto.conf`](mosquitto/mosquitto.conf) |
| Node-RED del Cloudlet (flujos y dashboard) | [`node-red/datos_nodered/`](node-red/datos_nodered/) |
| Firmware del nodo Parada P101 | [`firmware/parada_P101/`](firmware/parada_P101/) |
| Firmware del nodo Autobús AUT312 | [`firmware/autobus_AUT312/`](firmware/autobus_AUT312/) |

## Qué cambia respecto a la práctica 2

| | Práctica 2 | Práctica 3 |
|---|---|---|
| Broker MQTT | `test.mosquitto.org` (público, en Internet) | Mosquitto en el portátil (privado, en la red local) |
| Node-RED | Variable `MQTT_BROKER` = `test.mosquitto.org` | Variable `MQTT_BROKER` = `localhost` |
| Firmware | `MQTT_BROKER` = `test.mosquitto.org` | `MQTT_BROKER` = `CLOUDLET_IP`, que se define en `secretos.h` |
| Firmware, puerto serie | Se quedaba casi parado sin el monitor serie abierto | `Serial.setTxTimeoutMs(0)`: funciona igual con o sin monitor |

Los topics, los mensajes y el dashboard son los mismos. Los flujos son los de la práctica 2: solo cambia el valor de `MQTT_BROKER`.

## Puesta en marcha

El portátil y las dos placas tienen que estar en la misma WiFi de 2,4 GHz, y esa red tiene que dejar que los equipos se vean entre sí (eduroam no vale; el punto de acceso de un móvil, sí).

### 1. Broker MQTT

```bash
sudo apt install -y mosquitto mosquitto-clients   # solo la primera vez
sudo systemctl stop mosquitto                     # libera el puerto 1883 si el servicio está activo
mosquitto -c mosquitto/mosquitto.conf -v
```

`mosquitto.conf` abre el puerto 1883 a la red y acepta conexiones sin autenticación. Con `-v` se ve en la consola cada cliente que se conecta y cada mensaje.

Comprobación, en otros dos terminales:

```bash
mosquitto_sub -t "test/topic" -v
mosquitto_pub -t "test/topic" -m "Hola MQTT"
```

### 2. Solo si el Cloudlet es Windows con WSL2

WSL2 tiene una red interna que no se ve desde la WiFi. Hay que reenviar el puerto 1883 de Windows a WSL y abrirlo en el cortafuegos. En PowerShell **como administrador**:

```powershell
$ipWsl = (wsl hostname -I).Trim().Split(" ")[0]
netsh interface portproxy add v4tov4 listenport=1883 listenaddress=0.0.0.0 connectport=1883 connectaddress=$ipWsl
New-NetFirewallRule -DisplayName "MQTT Cloudlet 1883" -Direction Inbound -Protocol TCP -LocalPort 1883 -Action Allow
```

La IP de WSL cambia al reiniciar: si deja de funcionar, se borra el reenvío (`netsh interface portproxy delete v4tov4 listenport=1883 listenaddress=0.0.0.0`) y se repite la primera y la segunda línea.

### 3. Node-RED

```bash
npm install -g --unsafe-perm node-red             # solo la primera vez
cd node-red
(cd datos_nodered && npm install)                 # solo la primera vez
node-red --userDir ./datos_nodered
```

En Windows (PowerShell), con Mosquitto y Node-RED instalados en el propio Windows:

```powershell
mosquitto -c mosquitto\mosquitto.conf -v          # desde la carpeta de la práctica; si el servicio ya ocupa el puerto: net stop mosquitto
cd node-red\datos_nodered
npm install                                       # solo la primera vez
cd ..
node-red --userDir .\datos_nodered
```

No hay que pasar `--settings`: Node-RED coge el `settings.js` de `datos_nodered`.

Editor en http://localhost:1880 y dashboard en http://localhost:1880/dashboard. En la consola deben salir cuatro líneas `Connected to broker: mqtt://localhost:1883`.

### 4. Las placas

1. Mira la IP del portátil en la WiFi (`ipconfig` en Windows, `hostname -I` en Linux).
2. En la carpeta de cada sketch, copia `secretos.h.ejemplo` como `secretos.h` y pon la WiFi y esa IP en `CLOUDLET_IP`.
3. Sube el sketch (igual que en la práctica 2) y abre el monitor serie a 115200 baudios. Debe salir `Conectando al broker <IP>... conectado`, y en la consola de Mosquitto, la conexión de `napiot-P101-...` y `napiot-AUT312-...`.

## Pruebas

- **Ejercicio 1, datos de los nodos**: en el editor, pestaña **ESP32 (P2)**, el panel de Debug muestra la telemetría de las dos placas cada 5 s (nodo **Datos de los ESP32**).
- **Ejercicio 2, control de los actuadores**: en el dashboard, grupo **Control de actuadores (ESP32-S3)**: interruptores del zumbador y de la rampa del autobús, y cuadro de texto del altavoz de la parada. El estado real vuelve en los grupos **Nodo Parada P101** y **Nodo Autobús AUT312**.
- **Sin placas**: los grupos **Nodo Parada P101** y **Nodo Autobús AUT312** del dashboard quedan vacíos, porque solo muestran lo que publican las placas. El resto (por ejemplo, **Cargar E1**) funciona igual.
- **Sin Internet**: con el portátil y las placas en la red local y sin salida a Internet, todo lo anterior sigue funcionando. Solo se pierde el aviso de Open Weather Map.

La prueba completa del sistema (solicitud, llegada del autobús, zumbador o rampa) es la misma que en el [README de la práctica 2](../P2_ESP32%20%28Mario%20y%20Manuel%29/README.md).
