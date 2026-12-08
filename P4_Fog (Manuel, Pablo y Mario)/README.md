# Práctica 4: rediseño de la arquitectura para Fog Computing

Una Raspberry Pi pasa a ser el **dispositivo Fog** de la parada, con su propio broker Mosquitto y su propio Node-RED. Los nodos IoT se conectan primero a ella. El Cloudlet de la práctica 3, que es el portátil, sigue funcionando como **reserva**.

El Fog y el Cloudlet ejecutan **los mismos flujos de Node-RED**: lógica de las solicitudes, Open Weather Map, Debug y dashboard. Un puente MQTT une sus dos brokers, así que los dos ven los mismos mensajes y tienen el mismo estado. Solo publica el que está **activo**: normalmente el Fog, y el Cloudlet cuando el Fog no está.

| Qué | Dónde |
|---|---|
| Configuración de Mosquitto de la Raspberry: broker y puente con el Cloudlet | [`mosquitto/`](mosquitto/) |
| Node-RED, el mismo en el Fog y en el Cloudlet | [`node-red/datos_nodered/`](node-red/datos_nodered/) |
| Generador de los flujos a partir de los de la práctica 3 | [`node-red/generador/`](node-red/generador/) |
| Firmware del nodo Parada P101 | [`firmware/parada_P101/`](firmware/parada_P101/) |
| Firmware del nodo Autobús AUT312 | [`firmware/autobus_AUT312/`](firmware/autobus_AUT312/) |

## Arquitectura

```
                 Cloudlet (portátil, 172.21.144.48)              Open Weather Map
                 Mosquitto + Node-RED (ROL=cloudlet): en reserva        ▲
                          ▲                                             │ (los dos lo consultan;
                          │ puente MQTT (napiot26paradabus7k3/#,        │  solo publica el activo)
                          │ en los dos sentidos)                        │
   Dispositivo Fog (Raspberry Pi, 172.21.144.56, parada-accesible.local)
   Mosquitto + Node-RED (ROL=fog): activo
          ▲                         ▲
          │ MQTT                    │ MQTT        (si el Fog cae: directamente al Cloudlet)
   Parada P101 (ESP32-S3)    Autobús AUT312 (ESP32)
```

| | Práctica 3 (Cloudlet) | Práctica 4 (Fog) |
|---|---|---|
| Broker de los nodos | Solo el del portátil | Primero el de la Raspberry; si no responde, el del portátil |
| Cómo encuentran el broker | `CLOUDLET_IP` | Nombre mDNS `parada-accesible`, luego `FOG_IP` y luego `CLOUDLET_IP` |
| Node-RED | En el portátil | El mismo en los dos: el de la Raspberry activo y el del portátil en reserva |
| Brokers | Uno | Dos, unidos por un puente, que se comportan como uno solo |
| Si se cae la Raspberry | — | Las placas pasan al portátil y su Node-RED toma el relevo, con la solicitud en curso |
| Si se cae el portátil | El sistema deja de funcionar | No pasa nada: la Raspberry hace todo |

## 1. Dispositivo Fog: Mosquitto y Node-RED en la Raspberry Pi

La placa que tenemos es una **Raspberry Pi 3 Model B+** (1 GB de RAM) con Raspberry Pi OS de 64 bits, no la Pi 5 del enunciado. Los pasos son los mismos.

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y mosquitto mosquitto-clients
sudo cp mosquitto/fog.conf mosquitto/puente-cloudlet.conf /etc/mosquitto/conf.d/
sudo systemctl enable --now mosquitto

# Node-RED con el script oficial (instala también Node.js y el servicio nodered)
bash <(curl -sL https://raw.githubusercontent.com/node-red/linux-installers/master/deb/update-nodejs-and-nodered) --confirm-install --confirm-pi
sudo systemctl enable --now nodered
```

- `fog.conf` abre el puerto 1883 a la red, sin usuario, como en el Cloudlet. Por defecto, Mosquitto 2 solo acepta conexiones del propio equipo.
- En `puente-cloudlet.conf` hay que poner en `address` la IP del portátil.
- El servicio `nodered` arranca Node-RED con `node-red-pi`, que limita la memoria de Node.js. En esta Pi el límite es de 512 MB.

### Node-RED de la Raspberry

Se copian los ficheros de [`node-red/datos_nodered/`](node-red/datos_nodered/) a `~/.node-red` y se instalan los mismos paquetes que en el Cloudlet:

```bash
scp node-red/datos_nodered/{flows.json,package.json,settings.js} parada@parada-accesible.local:.node-red/
ssh parada@parada-accesible.local 'cd ~/.node-red && npm install'
```

El rol y la clave de Open Weather Map van en `~/.node-red/environment`, que el servicio `nodered` lee al arrancar. **Ese fichero no se sube al repositorio.**

```bash
cat > ~/.node-red/environment <<'EOF'
ROL=fog
OPENWEATHER_API_KEY=<tu clave>
EOF
chmod 600 ~/.node-red/environment
sudo systemctl restart nodered
```

Respecto a la práctica 3, `settings.js` tiene dos cambios:

- `mqttReconnectTime: 2000`: Node-RED vuelve a conectar con su broker 2 s después de perderlo. Por defecto tarda 15 s.
- `telemetry: { enabled: false }`: el editor no pregunta por las notificaciones de actualización.

Editor en `http://parada-accesible.local:1880` y dashboard en `http://parada-accesible.local:1880/dashboard/parada`.

### Dirección fija

El enunciado deja suponer que la Raspberry tiene una IP fija. El hotspot del móvil no permite reservar direcciones, así que se fija en la propia Raspberry, en el perfil de esa WiFi:

```bash
sudo nmcli con mod "<nombre de la WiFi>" ipv4.method manual ipv4.addresses 172.21.144.56/24 \
     ipv4.gateway 172.21.144.254 ipv4.dns "172.21.144.254 1.1.1.1"
```

Además, Raspberry Pi OS anuncia el nombre del equipo por mDNS (Avahi), así que la Raspberry también es `parada-accesible.local` en cualquier red que deje pasar mDNS.

## 2. Cloudlet: el mismo Node-RED, en reserva

En el portátil, Mosquitto se arranca como en la práctica 3, y Node-RED con los mismos flujos y `ROL=cloudlet`:

```bash
mosquitto -c "../P3_Cloudlet (Manuel, Pablo y Mario)/mosquitto/mosquitto.conf" -v
cd node-red && npm --prefix datos_nodered install
ROL=cloudlet OPENWEATHER_API_KEY=<tu clave> node-red --userDir ./datos_nodered
```

## 3. El puente MQTT entre el Fog y el Cloudlet

Los dos Mosquitto son brokers independientes: un mensaje publicado en uno no llega al otro. Sin unirlos, si la parada acaba en la Raspberry y el autobús en el portátil, ninguno de los dos Node-RED vería a las dos placas.

El **puente** une los dos brokers. El Mosquitto de la Raspberry se conecta al del portátil como un cliente más y reenvía en los dos sentidos los topics del proyecto ([`mosquitto/puente-cloudlet.conf`](mosquitto/puente-cloudlet.conf)):

```
connection cloudlet
address 172.21.144.48:1883
topic napiot26paradabus7k3/# both 1
notifications true
notification_topic napiot26fog/estado
```

Con `notifications`, Mosquitto publica el estado del puente en `napiot26fog/estado`, retenido: `1` cuando se conecta y `0` cuando se cae. El `0` lo publica el Cloudlet como última voluntad si la Raspberry desaparece sin avisar. Lo usan las placas, para volver al Fog en cuanto se levanta, y el Node-RED del Cloudlet, para saber si le toca trabajar.

## 4. Fog activo y Cloudlet en reserva

Los dos Node-RED reciben todo lo que pasa por el puente y procesan lo mismo, así que tienen el mismo estado. Pero si los dos publicaran, cada solicitud recibiría dos respuestas. Por eso, antes de los nodos MQTT out de la lógica (pestaña **Nube**) y del aviso de Open Weather Map (pestaña **ESP32 (P2)**), hay un filtro, **¿Este Node-RED es el activo?**, que deja pasar los mensajes solo en el Node-RED activo.

El rol lo decide la pestaña nueva **Fog y Cloudlet** a partir de la variable de entorno `ROL`:

| | Activo cuando |
|---|---|
| `ROL=fog` | Está conectado a su broker |
| `ROL=cloudlet` | Está conectado a su broker y no ve al Fog trabajando. Eso ocurre si el puente está caído (`napiot26fog/estado` distinto de `1`) o si no le llega el latido del Node-RED del Fog desde hace 5 s |

- **Latido.** El Node-RED del Fog publica `fog` en `napiot26paradabus7k3/nube/activo` cada 2 s mientras está activo. Así, el Cloudlet no deja el control en cuanto vuelve el broker de la Raspberry, sino cuando vuelve su Node-RED. Y si se cae solo el Node-RED de la Raspberry, el Cloudlet toma el control a los 5 s.
- **Mismo escenario en los dos.** El nodo **Horarios** ya no carga el escenario directamente. Lo publica, retenido y con la hora de carga, en `napiot26paradabus7k3/nube/escenario`, y los dos gestores lo cargan desde ahí con la misma hora de inicio. Da igual en qué dashboard se pulse el botón.
- **Mismo estado de las solicitudes.** El gestor publica, retenido, el estado de las solicitudes en `napiot26paradabus7k3/nube/solicitudes`, con la hora del último cambio. El otro Node-RED lo adopta si es más reciente que el suyo. Así recupera un mensaje que perdió mientras estaba sin broker, y no se fía de un mensaje viejo que el broker de la Raspberry recupera de disco al volver.
- **Al pasar a activo**, el gestor vuelve a publicar los mensajes retenidos con su estado real: asignaciones de los autobuses, próximos autobuses y estado de las solicitudes.
- **Open Weather Map** se consulta en los dos, cada uno con la clave de su entorno, pero solo el activo manda el aviso de suelo mojado a la parada.
- Los **controles manuales del dashboard** (zumbador, rampa y altavoz) no pasan por el filtro: funcionan desde el dashboard de cualquiera de los dos.

Los flujos de [`datos_nodered/flows.json`](node-red/datos_nodered/flows.json) se generan a partir de los de la práctica 3 con [`generador/gen_p4.py`](node-red/generador/gen_p4.py):

```bash
python3 "P4_Fog (Manuel, Pablo y Mario)/node-red/generador/gen_p4.py" "P3_Cloudlet (Manuel, Pablo y Mario)/node-red/datos_nodered/flows.json" \
        "P4_Fog (Manuel, Pablo y Mario)/node-red/datos_nodered/flows.json"
```

Para cargarlos sin reiniciar Node-RED, se usa su API:

```bash
curl -X POST http://<IP>:1880/flows -H "Content-Type: application/json" \
     -H "Node-RED-Deployment-Type: full" --data-binary @"P4_Fog (Manuel, Pablo y Mario)/node-red/datos_nodered/flows.json"
```

## 5. Nodos IoT: primero el Fog y, si no, el Cloudlet

Los dos sketches hacen lo mismo:

1. Al conectar, buscan el Fog por su nombre mDNS (`FOG_HOST`). Si no contesta en 1 s, prueban su IP fija (`FOG_IP`).
2. Si el Fog no acepta la conexión en 1,5 s, se conectan al Cloudlet (`CLOUDLET_IP`).
3. Si estando en el Fog se pierde la conexión, se pasan al Cloudlet. Si el broker se para, lo notan al momento; si la Raspberry desaparece de golpe, por el keepalive de 10 s.
4. Estando en el Cloudlet, se suscriben a `napiot26fog/estado`. Cuando llega un `1`, todas las placas vuelven al Fog a la vez. Por si ese aviso no llegara, cada 60 s comprueban además si el Fog acepta conexiones.

La telemetría lleva un campo nuevo, `broker`, que vale `"fog"` o `"cloudlet"`. El comando `e` del monitor serie también dice a qué broker está conectada la placa.

El sketch del autobús compila para **ESP32-S3** y para **ESP32 clásica**. En la clásica usa los pines del diseño en Fritzing: zumbador en GPIO25, servo en GPIO15 y LED en GPIO2.

### Cargar el firmware

1. En la carpeta de cada sketch, copia `secretos.h.ejemplo` como `secretos.h` y rellena la WiFi, el nombre y la IP del Fog y la IP del Cloudlet.
2. Elige la placa: **ESP32S3 Dev Module** con **USB CDC On Boot: Enabled**, o **ESP32 Dev Module** para la ESP32 clásica.
3. Instala las librerías PubSubClient y ArduinoJson. `ESPmDNS` viene con el paquete esp32.

Con arduino-cli:

```bash
arduino-cli compile --upload -p /dev/ttyACM0 --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc,FlashSize=16M,PSRAM=opi" firmware/parada_P101
arduino-cli compile --upload -p /dev/ttyUSB0 --fqbn esp32:esp32:esp32 firmware/autobus_AUT312
```

## Pruebas

**Ejercicio 1.** En el editor de Node-RED de la Raspberry, en la pestaña **ESP32 (P2)**, el nodo Debug **Datos de los ESP32** muestra la telemetría de las dos placas cada 5 s. El mismo nodo la escribe en el log del sistema:

```bash
ssh parada@parada-accesible.local 'sudo journalctl -u nodered -f'
```

**Ejercicio 2.** En `http://parada-accesible.local:1880/dashboard/parada`, grupo **Control de actuadores**, están los interruptores del zumbador y de la rampa del autobús y el cuadro de texto del altavoz de la parada. El estado real de las placas se ve en los grupos **Nodo Parada P101** y **Nodo Autobús AUT312**, que también dicen a qué broker está conectada cada una. El grupo **Fog y Cloudlet** dice si ese Node-RED es el activo y cómo está el Fog.

**Ejercicio 3.** Con las placas conectadas al Fog, se para y se vuelve a arrancar su broker:

```bash
ssh parada@parada-accesible.local 'sudo systemctl stop mosquitto'    # placas y lógica pasan al Cloudlet
ssh parada@parada-accesible.local 'sudo systemctl start mosquitto'   # las placas vuelven al Fog en 1 s
```

Para seguirlo:

```bash
mosquitto_sub -h <IP del Cloudlet> -v -t 'napiot26fog/estado' -t 'napiot26paradabus7k3/+/+/conexion'
```

En el log de los dos Node-RED, el Debug **Cambios de rol** dice cuándo cada uno pasa a activo o a reserva.

La prueba completa, con el Fog cayendo a mitad de una solicitud y el Cloudlet terminándola, está en la Wiki, en la página [Dispositivo Fog](https://github.com/mariovila/parada-accesible/wiki/Dispositivo-Fog).
