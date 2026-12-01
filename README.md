# Royal League

Liga escolar mixta para las clases de EF. La app es un único archivo, `index.html`.

## Puesta en marcha con Claude Code
1. Descomprime esta carpeta en tu ordenador, por ejemplo en `~/Proyectos/royal-league`.
2. Descarga el `index.html` actual desde el artefacto (https://claude.ai/artifact/N6rL8LVMB3XcrN9K3AGjtS → menú ⋯ → Descargar) y ponlo en la raíz de esta carpeta.
3. Abre una terminal en la carpeta y ejecuta:
   ```
   git init && git add . && git commit -m "Royal League v3"
   claude
   ```
4. Para desplegar (solo la primera vez): `npm i -g netlify-cli && netlify login && netlify link` y elige `royal-league-escolar`. Después, para publicar: `netlify deploy --prod --dir .`

## Estructura
- `index.html`: la app (lo añades tú en el paso 2)
- `CLAUDE.md`: contexto y reglas que Claude Code lee automáticamente
- `supabase/royal-league-supabase.sql`: esquema de la nube (opcional)
- `netlify.toml`: configuración del despliegue

## Nube (opcional)
Ejecuta el SQL en el SQL Editor de Supabase, pon la URL de Netlify como Site URL en Authentication y pega la URL y la anon key en el panel "Nube de la liga".
