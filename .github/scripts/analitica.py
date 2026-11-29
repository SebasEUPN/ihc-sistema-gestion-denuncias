# Prueba del registro de uso con Google Analytics (Playwright).
# En localhost js/analitica.js no envía nada a Google: los eventos quedan en window.dataLayer
# y aquí se revisa qué se habría enviado. Resultado en <carpeta>/analitica.txt
import asyncio, json, os, sys
from collections import Counter
from playwright.async_api import async_playwright
SD = "http://localhost:8080"; PC = "http://localhost:8081"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
lineas, fallas = [], [0]

def ok(nombre, cond, detalle=""):
    lineas.append(f"  [{'OK' if cond else 'FALLA'}] {nombre}{(' = ' + str(detalle)) if detalle != '' else ''}")
    if not cond: fallas[0] += 1

async def capa(page):
    # Cada entrada de dataLayer es la lista de argumentos de gtag()
    return await page.evaluate("JSON.stringify(window.dataLayer.map(a => Array.from(a)))")

def eventos(crudo):
    return [(e[1], e[2] if len(e) > 2 else {}) for e in json.loads(crudo) if e and e[0] == "event"]

def resumen(titulo, crudo):
    ev = eventos(crudo)
    lineas.append(f"  {titulo}: {len(ev)} eventos -> " + ", ".join(f"{k} x{v}" for k, v in Counter(n for n, _ in ev).most_common()))
    rutas = [p.get("page_path") for n, p in ev if n == "page_view"]
    lineas.append("  recorrido de pantallas: " + " → ".join(rutas))
    clics = [f"{p.get('elemento')} [{p.get('zona')}]" for n, p in ev if n == "clic"]
    lineas.append("  clics: " + " | ".join(clics[:25]))
    return ev

PROHIBIDO = ["PNP-2045", "ADM-0001", "Demo1234", "D-000584", "123456", "000000", "45821763", "Carlos", "Mendoza", "@pnp", "@mpfn", "Administrador Principal"]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        # ---------------- Sistema de gestión ----------------
        lineas.append("== Sistema de gestión")
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="es-PE")
        page = await ctx.new_page()
        await page.goto(SD); await page.wait_for_timeout(2000)
        ok("no carga el script de Google en localhost", await page.evaluate("!document.querySelector('script[src*=googletagmanager]')"))
        ok("configuración sin vista automática", '"send_page_view":false' in await capa(page))
        # Inicio de sesión rechazado
        await page.select_option("#role", "policia"); await page.fill("#institutionCode", "PNP-2045"); await page.fill("#password", "Clave-incorrecta")
        await page.click("#loginForm button[type=submit]"); await page.wait_for_timeout(1500)
        # Inicio correcto: el tutorial se abre solo, se avanza 2 pasos y se sale
        await page.fill("#password", "Demo1234"); await page.click("#loginForm button[type=submit]"); await page.wait_for_timeout(4000)
        for _ in range(2): await page.click('[data-tour="siguiente"]'); await page.wait_for_timeout(350)
        await page.click('.tour-saltar'); await page.wait_for_timeout(400)
        await page.click('#mainNav [data-page="denuncias"]'); await page.wait_for_timeout(1500)
        await page.locator("button.action-icon.edit:visible").first.click(); await page.wait_for_timeout(1500)
        await page.click('#mainNav [data-page="reports"]'); await page.wait_for_timeout(1500)
        await page.evaluate("document.body.dataset.colorMode = 'dark'"); await page.wait_for_timeout(200)
        await page.click("#textLarger"); await page.wait_for_timeout(200)
        await page.click("#logoutBtn"); await page.wait_for_timeout(400); await page.click("#confirmLogout"); await page.wait_for_timeout(1500)
        crudo = await capa(page)
        ev = resumen("policía", crudo)
        nombres = {n for n, _ in ev}
        for n in ["page_view", "clic", "formulario_enviado", "inicio_sesion", "tutorial_inicio", "tutorial_paso", "tutorial_fin", "modo_color", "cierre_sesion"]:
            ok(f"evento {n}", n in nombres)
        rutas = [p.get("page_path") for n, p in ev if n == "page_view"]
        for r in ["/loginScreen", "/dashboard", "/denuncias", "/detail", "/reports"]:
            ok(f"pantalla {r}", r in rutas)
        ok("sin vistas repetidas seguidas", all(a != b2 for a, b2 in zip(rutas, rutas[1:])), rutas)
        ok("inicio de sesión rechazado y correcto", [p.get("resultado") for n, p in ev if n == "inicio_sesion"] == ["rechazado", "correcto"])
        ok("perfil del usuario (sin identidad)", '"user_properties",{"perfil":"policia"}' in crudo)
        fin = [p for n, p in ev if n == "tutorial_fin"]
        ok("tutorial: automático y saltado en el paso 3", fin and fin[0].get("resultado") == "saltado" and fin[0].get("paso") == 3 and any(p.get("origen") == "automatico" for n, p in ev if n == "tutorial_inicio"), fin)
        ok("tutorial: el paso de bienvenida no lleva el nombre", any(p.get("titulo_paso") == "Bienvenida" for n, p in ev if n == "tutorial_paso"))
        ok("clic en menú con destino", any(p.get("destino") == "reports" and p.get("zona") == "mainNav" for n, p in ev if n == "clic"))
        ok("clic en una denuncia sin su código", any(str(p.get("elemento")).endswith("· denuncia") for n, p in ev if n == "clic"))
        ok("zona de accesibilidad", any(p.get("elemento") == "A+" and p.get("zona") == "barra_accesibilidad" for n, p in ev if n == "clic"))
        ok("modo de color", any(p.get("modo") == "dark" for n, p in ev if n == "modo_color"))
        ok("formulario de acceso: solo su nombre", [p.get("formulario") for n, p in ev if n == "formulario_enviado"][:1] == ["loginForm"])
        presentes = [x for x in PROHIBIDO if x.lower() in crudo.lower()]
        ok("ningún dato personal enviado", not presentes, presentes)
        await ctx.close()

        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="es-PE")
        await ctx.add_init_script("localStorage.setItem('sgd-tutorial-visto-ADM-0001','1')")
        page = await ctx.new_page()
        await page.goto(SD); await page.wait_for_timeout(1500)
        await page.select_option("#role", "admin"); await page.fill("#institutionCode", "ADM-0001"); await page.fill("#password", "Demo1234")
        await page.click("#loginForm button[type=submit]"); await page.wait_for_timeout(3500)
        await page.click('#mainNav [data-page="reports"]'); await page.wait_for_timeout(2500)
        await page.select_option("#repSituacion", "POR_VENCER"); await page.wait_for_timeout(300)
        await page.locator("#reportFilterForm button[type=submit]").first.click(); await page.wait_for_timeout(2000)
        await page.click('#mainNav [data-page="backup"]'); await page.wait_for_timeout(1500)
        crudo = await capa(page)
        ev = resumen("administrador", crudo)
        ok("filtro elegido (por vencer)", any(n == "seleccion" and p.get("campo") == "repSituacion" and "Por vencer" in str(p.get("valor")) for n, p in ev))
        ok("consulta del reporte", any(n == "formulario_enviado" for n, p in ev))
        ok("perfil administrador", '"user_properties",{"perfil":"admin"}' in crudo)
        presentes = [x for x in PROHIBIDO if x.lower() in crudo.lower()]
        ok("ningún dato personal enviado", not presentes, presentes)
        await ctx.close()

        # ---------------- Portal ciudadano ----------------
        lineas.append("== Portal ciudadano")
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, locale="es-PE")
        page = await ctx.new_page()
        await page.goto(PC); await page.wait_for_timeout(2000)
        ok("no carga el script de Google en localhost", await page.evaluate("!document.querySelector('script[src*=googletagmanager]')"))
        await page.keyboard.press("Escape"); await page.wait_for_timeout(300)
        await page.fill("#caseCode", "D-999999"); await page.click("#lookupForm button[type=submit]"); await page.wait_for_timeout(1500)
        await page.fill("#caseCode", "D-000584"); await page.click("#lookupForm button[type=submit]"); await page.wait_for_timeout(1800)
        await page.keyboard.press("Escape"); await page.wait_for_timeout(300)
        await page.fill("#citizenPin", "000000"); await page.click("#pinForm button[type=submit]"); await page.wait_for_timeout(1500)
        await page.fill("#citizenPin", "123456"); await page.click("#pinForm button[type=submit]"); await page.wait_for_timeout(2500)
        await page.keyboard.press("Escape"); await page.wait_for_timeout(300)
        tabs = page.locator("#evidenceSection [role=tab]")
        if await tabs.count() > 1: await tabs.nth(1).click(); await page.wait_for_timeout(400)
        await page.click("#backCases"); await page.wait_for_timeout(1500)
        await page.keyboard.press("Escape"); await page.wait_for_timeout(300)
        await page.click("#logoutTop"); await page.wait_for_timeout(1500)
        crudo = await capa(page)
        ev = resumen("ciudadano", crudo)
        rutas = [p.get("page_path") for n, p in ev if n == "page_view"]
        for r in ["/home", "/verify", "/result", "/cases"]:
            ok(f"pantalla {r}", r in rutas)
        ok("consulta: no encontrada y encontrada", [p.get("resultado") for n, p in ev if n == "consulta_codigo"] == ["no_encontrado", "encontrado"])
        ok("PIN: rechazado y correcto", [p.get("resultado") for n, p in ev if n == "verificar_pin"] == ["rechazado", "correcto"])
        ok("salir de la consulta", any(n == "salir_consulta" for n, _ in ev))
        ok("tutorial saltado con Esc", any(n == "tutorial_fin" and p.get("resultado") == "saltado" for n, p in ev))
        ok("títulos de pantalla legibles", any(p.get("page_title") == "Detalle de la denuncia" for n, p in ev if n == "page_view"))
        presentes = [x for x in PROHIBIDO + ["D-999999"] if x.lower() in crudo.lower()]
        ok("ningún dato personal enviado (ni código ni PIN)", not presentes, presentes)
        await ctx.close()
        await b.close()

try:
    asyncio.run(main())
except Exception as e:
    lineas.append(f"  [FALLA] la prueba se interrumpió: {str(e).splitlines()[0]}"); fallas[0] += 1
lineas.append(f"== RESULTADO ANALYTICS: {fallas[0]} fallas")
open(f"{OUT}/analitica.txt", "w").write("\n".join(lineas) + "\n")
print("\n".join(lineas))
