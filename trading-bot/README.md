# Bot de análisis de perps (BTC · ETH · SOL · HYPE)

Cada día a las 08:00 y 20:00 (hora de España) envía a Telegram:

- Un resumen con precio, variación 24h y funding de cada moneda.
- Un gráfico 4h por moneda con soportes (verde), resistencias (rojo), EMA 20/50/200 y RSI.
- El sesgo (alcista / bajista / neutral), escenarios de ruptura y una idea con stop a 1 ATR.
- Los titulares más relevantes de CoinDesk, Cointelegraph, The Block y Decrypt.
- Contexto macro: S&P 500 (futuros ES) con niveles y sesgo diario, Nasdaq, VIX, DXY,
  correlación BTC–S&P de 30 días y una lectura risk-on / risk-off para BTC.

Además, `news.py` manda cada 4 horas (00, 04, 12 y 16 h) solo los titulares nuevos de
esa ventana; de noche llega en silencio. Si no hay nada relevante, no envía nada.

Datos: API pública de Hyperliquid (velas, funding, open interest) y Yahoo Finance (índices). Gratis, sin claves.

## Tus posiciones y alertas

Edita `positions.json` con tus posiciones (entrada, tamaño, colateral, apalancamiento,
liquidación). Con eso:

- Cada informe añade bajo el gráfico de esa moneda tu PnL aproximado, la distancia a
  liquidación, el nivel que invalidaría el hold y sugerencias de stop o de apalancamiento.
- El workflow **Alertas de posiciones** revisa cada 4h, al cierre de vela, y solo te escribe si
  hay una señal muy bajista: cierre bajo un soporte clave, cruce bajista EMA20/50 con RSI débil,
  pérdida de EMA200, funding > 50% APR, S&P 500 cayendo más del 2% o precio a menos del 10% de
  tu liquidación.

El precio de referencia es el mark de Hyperliquid: puede diferir un poco del de Jupiter.

## Puesta en marcha (5 minutos)

1. En Telegram abre **@BotFather** → `/newbot` → copia el **token**.
2. Escribe cualquier cosa a tu bot nuevo (así el bot detecta tu chat solo).
3. En GitHub: repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - `TELEGRAM_TOKEN` = el token
   - `TELEGRAM_CHAT_ID` (opcional) = id del chat, si quieres fijarlo o enviarlo a un grupo
4. Pestaña **Actions → Trading bot (perps) → Run workflow** para probarlo al momento.

## Probar en local

```bash
pip install -r requirements.txt
python bot.py --demo      # datos de prueba, sin red
python bot.py --dry-run   # datos reales, guarda en out/ sin enviar
```

Cambiar monedas: variable `COINS` en `.github/workflows/trading-bot.yml`.

## Cómo leer el sesgo

Score de -6 a +6: precio vs EMA50 y EMA200, cruce EMA20/50, pendiente de EMA20,
RSI extremo y funding extremo (funding muy positivo = longs saturados).
≥ +2 alcista, ≤ -2 bajista, resto neutral.

> Es análisis técnico automático, no una predicción ni consejo financiero.
> Reglas: apalancamiento ≤ 3x, riesgo ≤ 1% por operación, stop al abrir, margen aislado.
