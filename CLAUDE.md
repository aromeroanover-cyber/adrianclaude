# Royal League · contexto para Claude Code

App web para las clases de Educación Física (Colegio Atalaya, Secundaria y Bachillerato). Es una liga escolar mixta de fútbol, voleibol, baloncesto y colpbol, con cartas de juego que cambian el partido. La usan el profesor (Adrián) y el alumnado (en modo alumno).

## Stack

- Un solo archivo: `index.html` (HTML + CSS + JS vanilla, sin build). Si no hace falta, no meter frameworks.
- Nube opcional: Supabase (tablas `rl_leagues`, `rl_submissions` y la función `rl_get_league`). El esquema está en `supabase/royal-league-supabase.sql` (es copia de la constante `CLOUD_SQL` de `index.html`; si cambias una, cambia la otra).
- Hosting: Netlify, sitio `royal-league-escolar` (siteId `bb1c2ed4-6a65-4b01-b124-a73e373de089`), https://royal-league-escolar.netlify.app

## Funcionalidades actuales (v3)

- Liga mixta con equipos, partidos y clasificación; cartas de juego.
- Dado digital para el último minuto de los partidos de fútbol: el número que sale son los jugadores por equipo durante 1 minuto, siempre mixto.
- Chica/chico por jugador (dato privado: no se expone al alumnado), alineación y minutos jugados.
- Reloj con la hora real y la pantalla siempre encendida (Wake Lock).
- Exportación a CSV y botones grandes pensados para móvil o tablet en la pista.
- Modo demo con `#demo`. Muestra la etiqueta PRUEBAS cuando no se abre desde el dominio oficial.
- Nube: configurable en el panel "Nube de la liga" o con `window.RL_CLOUD = { url, key }` al inicio del archivo (la clave es la anon key de Supabase).

## Reglas de trabajo

1. Subir `APP_VERSION` (está en la cabecera del script) en cada cambio.
2. Probar en local antes de desplegar: `npx serve .` o abrir `index.html`. Probar también `#demo`.
3. Desplegar a producción solo cuando Adrián lo pida: `netlify deploy --prod --dir .` (con el sitio enlazado mediante `netlify link`).
4. Privacidad: el alumnado es menor de edad. No subir nunca datos personales a la nube que no estén en `priv`. La función `rl_get_league` quita `priv`.
5. Textos de la interfaz en español. Diseño pensado primero para móvil.

## Ideas pendientes

- Feedback del alumnado recogido por Classroom (11 cursos): revisarlo y convertirlo en mejoras.
