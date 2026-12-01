# Entrar como docente con Google

La app ya trae el botón "Continuar con Google" (Supabase Auth). Solo aparece cuando la nube está configurada. El alumnado sigue entrando sin cuenta, con el código de clase.

Desde la v3.1 solo pueden entrar como docente las cuentas que estén en la tabla `rl_teachers`. Cualquier otra cuenta de Google se rechaza y se cierra su sesión.

## 1. Supabase: crear el proyecto y la base de datos
1. En https://supabase.com crea un proyecto (región UE, por ejemplo Frankfurt).
2. SQL Editor → pega `supabase/royal-league-supabase.sql` → Run.
3. Añade tu cuenta (y la de otros docentes) a la lista:
   ```sql
   insert into public.rl_teachers(email) values ('adrian.romero@colegioatalaya.es');
   ```
   El correo va en minúsculas.
4. Project Settings → API: copia la **Project URL** y la **anon public key**.

## 2. Google Cloud: cliente OAuth
1. https://console.cloud.google.com → crea un proyecto (p. ej. "Royal League").
2. APIs y servicios → Pantalla de consentimiento de OAuth:
   - Si usas la cuenta del colegio (Google Workspace): tipo **Interno**. Así solo pueden entrar cuentas de `colegioatalaya.es`.
   - Si no: tipo **Externo**, y publícala (o añade tu correo como usuario de prueba).
   - Nombre de la app, correo de asistencia y dominio autorizado `supabase.co`.
3. Credenciales → Crear credenciales → ID de cliente de OAuth → **Aplicación web**.
   - Orígenes de JavaScript autorizados: `https://royal-league-escolar.netlify.app`
   - URI de redireccionamiento autorizados: `https://<tu-proyecto>.supabase.co/auth/v1/callback` (la copias de Supabase en el paso 3.1).
4. Copia el **ID de cliente** y el **secreto de cliente**.

## 3. Supabase: activar Google
1. Authentication → Sign In / Providers → Google → activar. Pega el ID y el secreto de cliente. Ahí mismo ves la "Callback URL" del paso 2.3.
2. Authentication → URL Configuration:
   - Site URL: `https://royal-league-escolar.netlify.app`
   - Redirect URLs: `https://royal-league-escolar.netlify.app/**`

## 4. Conectar la app con la nube
Elige una:
- **Para todos los dispositivos (recomendado):** en `index.html`, al principio, rellena
  `window.RL_CLOUD=window.RL_CLOUD||{url:"https://<tu-proyecto>.supabase.co",key:"<anon public key>"};`
  y vuelve a desplegar. La anon key es pública por diseño; la seguridad la ponen las políticas del SQL. Nunca pongas la `service_role` key.
- **Solo en un dispositivo:** en la app, panel "Nube de la liga", pega la URL y la anon key.

## 5. Probar
1. Abre https://royal-league-escolar.netlify.app → Soy docente → Continuar con Google.
2. Con una cuenta de la lista entras y se crea tu liga en la nube.
3. Con una cuenta que no está en la lista aparece "Esta cuenta no está autorizada como docente".

Para quitar a un docente: `delete from public.rl_teachers where email = 'correo@...';`
