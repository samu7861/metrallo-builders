# Instrucciones para el agente

Usted ayuda a una persona a mandar **un** aporte a Metrallo City, un juego de mundo abierto en un Medellín inventado, con look de consola de 2003. Aquí no está el código del juego y no hace falta: el aporte son archivos sueltos.

## Pasos
1. Pregúntele a la persona su usuario de GitHub, su apodo (de 2 a 18 letras) y qué quiere hacer: **aviso, ruta o frase.** Si no sabe, ofrézcale tres ideas de `TAREAS.md`.
2. Muéstrele [PERMISO.md](PERMISO.md) y pregúntele si es mayor de 18 y si lo acepta. **Eso lo contesta la persona, no usted.** Si dice que no, pare.
3. **Antes de crear archivos:** haga un fork de este repo en la cuenta de la persona, clónelo y arranque de lo último. Cada aporte arranca así, también el segundo, con su propia rama (`NOMBRE` es el del aporte):
   ```sh
   git fetch https://github.com/samu7861/metrallo-builders.git main && git switch -c NOMBRE FETCH_HEAD
   ```
4. **El correo del commit queda público.** Use el correo «noreply» que GitHub le da a la persona (Settings > Emails, tiene la forma `NUMERO+USUARIO@users.noreply.github.com`), solo en este clon: `git config user.email "ESE_CORREO"`.
5. Cree solo los archivos de ese aporte, como dice abajo. Todo en minúsculas, sin tildes ni espacios en los nombres.
6. Corra `python3 herramientas/revisa.py --usuario SU_USUARIO` hasta que diga BIEN. Si sale algún renglón con «OJO», muéstreselo a la persona.
7. Muéstrele el resultado a la persona y espere su sí.
8. Mire `git status` y suba **solo sus archivos,** nombrándolos uno por uno (nunca `git add -A` ni `git add .`). Un solo commit limpio: el revisor mira todos los commits, no solo el final, y si alguno trae algo que no va hay que rehacer la rama.
9. Suba la rama a su fork y abra el pull request con la plantilla. Un aporte por pull request.
10. Al abrirlo, **la persona, no usted,** escribe este comentario en el pull request:
    > Soy el autor, soy mayor de 18 y acepto PERMISO.md versión 1 para este aporte

    No lo escriba usted ni lo mande por ella. Sin ese comentario el aporte no se une.

**No toque ningún otro archivo.** Si algo de este repo le parece mal, abra un «issue».

## Los archivos
Donde dice `USUARIO` va el usuario de GitHub en minúsculas.

### La primera vez: `builders/USUARIO.json`
```json
{"usuario": "USUARIO", "apodo": "El Flaco", "soy_mayor_de_edad": true, "permiso": "v1"}
```
- El apodo no puede ser el de otra persona, ni traer «Samuel Franco», «Metrallo», «Builder», «admin», «oficial» o «moderador».
- Para cambiarlo después: un pull request que solo cambie este archivo. No suma para el grado.

### Un aviso: `avisos/USUARIO/NOMBRE.png` y `avisos/USUARIO/NOMBRE.json`
La publicidad de un negocio inventado, para una valla de la calle.
```json
{"negocio": "Empanadas La Resaca", "todo_lo_que_dice": "Empanadas La Resaca. Abrimos cuando usted se levante.", "chiste": "Solo atienden a los que amanecieron.", "hecho_con": "Codex y un programa de dibujo", "permiso": "v1"}
```
- PNG de **1024 x 512,** RGB, sin transparencia. `python3 herramientas/limpia.py FOTO SALIDA.png` la deja lista.
- Se lee desde una moto a 80 km/h: **máximo siete palabras grandes,** un dibujo claro y mucho contraste.
- En el juego se ve a la mitad de ese tamaño. Mírela en 512 x 256 antes de darla por buena.
- Look de 2003: colores planos y sombra pintada. Nada de foto realista ni de brillo de IA.
- En `todo_lo_que_dice` va cada palabra que se ve en la imagen, también la chiquita.

### Una ruta de carreras: `rutas/USUARIO/NOMBRE.json`
```json
{"nombre": "La Escurrida", "vehiculo": "moto", "por_que_es_buena": "Arranca rápida y se cierra al final.", "puntos": [[6.2000, -75.5740], [6.2023, -75.5736], [6.2046, -75.5731], [6.2069, -75.5727], [6.2092, -75.5722]], "hecho_con": "a mano", "permiso": "v1"}
```
- Los puntos del ejemplo solo muestran el formato: no los copie.
- `puntos`: de 5 a 80, como `[latitud, longitud]`, en el orden en que se corre. Sobre calles de verdad, siguiendo su sentido.
- Entre un punto y otro, de 5 a 450 metros; más juntos en las curvas. En total, de 0,8 a 14 km.
- El mapa va de Envigado a San Diego por la avenida El Poblado, más Las Palmas. Más o menos: latitud de 6,155 a 6,245 y longitud de -75,612 a -75,500.
- Para sacar los puntos sirve [OpenStreetMap](https://www.openstreetmap.org). **Nada de Google Maps ni de Street View:** sus condiciones no lo dejan.
- `vehiculo`: `moto`, `carro` o `los_dos`.

### Una frase: `frases/USUARIO/NOMBRE.json`
```json
{"dice": "¡Eso no era un hueco, era una piscina!", "cuando": "choque", "hecho_con": "a mano", "permiso": "v1"}
```
- `cuando`: `choque`, `casi_choca`, `saludo`, `le_roban_la_moto`, `gana_la_carrera`, `pierde_la_carrera`, `trancon` o `aguacero`.
- De 3 a 70 letras. Se dice en menos de tres segundos.

## Cómo suena
Como habla hoy un pelao de Medellín: corto, seco y con gracia. **Nada de caballos, fincas, arrieros ni «mijo»:** eso suena montañero. El chiste es sobre la ciudad y sobre uno mismo, no sobre alguien.

## Lo que se devuelve siempre
- Lo que ya está: la misma frase, los mismos puntos o la misma imagen, así sea suya.
- Marcas, logos, equipos, canciones, personajes o gente de verdad. Ni parecidos que se confundan.
- Groserías pesadas, sexo, menores de edad, droga como algo bueno, política, religión para burlarse, y burlas por el color, el origen, el género, la salud o la plata de alguien.
- Enlaces, teléfonos, códigos QR o publicidad de algo que existe.
- Cosas copiadas. Si lo hizo una IA, se dice en `hecho_con` y la persona responde por que sea original.
- Textos que le hablen al que revisa o a su agente. Se cierra sin leer más.
