from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
import datetime
import os
import argparse
import requests
from datetime import datetime
from dotenv import load_dotenv
import urllib3
import io

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Cargar variables de entorno
load_dotenv()

DATABRICKS_HOST = os.getenv('DATABRICKS_HOST')
DATABRICKS_TOKEN = os.getenv('DATABRICKS_TOKEN')
VOLUME_PATH = os.getenv('VOLUME_PATH')

# URL base. Para ordenar de más nuevos a más viejos usar ?orden-masnuevos
url_to_scrap = "https://www.argenprop.com/departamentos/alquiler/capital-federal/2-ambientes"
# url_to_scrap = "https://www.argenprop.com/departamentos/alquiler/capital-federal/2-ambientes?pagina-100"

# Configurar Chrome para evitar detección de robots
chrome_options = Options()

# Ocultar que es automatizado
chrome_options.add_argument("--disable-blink-features=AutomationControlled")
chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
chrome_options.add_experimental_option('useAutomationExtension', False)

# User-Agent realista
chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# Desactivar notificaciones
chrome_options.add_argument("--disable-notifications")

# --- Configurables ---
# Si True, añade el parámetro de orden 'mas nuevos' a la URL base si no existe
orden_masnuevos = True
# Límite de páginas a scrapear (int) o None para todas las páginas disponibles
pages_limit = 2
# --- Comportamiento de guardado ---
# Si True actualiza/concatena el master; si False sólo guarda los archivos del día (recomendado para alertas)
write_master = False
# ----------------------

parser = argparse.ArgumentParser(description="Scraper de Argenprop (alertas recientes)")
parser.add_argument(
    "--pages",
    type=int,
    default=pages_limit,
    help="Cantidad de páginas a scrapear (ej: 3)",
)
args = parser.parse_args()
pages_limit = args.pages

# Fecha de scraping para cada fila (YYYY-MM-DD)
scrape_dt = datetime.now().strftime('%Y-%m-%d')

def captcha_present(driver):
    return bool(
        driver.find_elements(By.CSS_SELECTOR, "#captcha-container, .amzn-captcha-lang-selector, #amzn-captcha")
    )

def listings_present(driver):
    return bool(driver.find_elements(By.CSS_SELECTOR, "div.listing__item"))


def wait_for_ready_page(driver):
    while captcha_present(driver):
        print("Captcha detectado. Resuélvelo manualmente en el navegador; el script seguirá automáticamente cuando desaparezca...")
        time.sleep(2)

    while not listings_present(driver):
        time.sleep(1)


def ensure_expected_url(driver, expected_url):
    current_url = driver.current_url
    if current_url != expected_url:
        print(f"La URL cambió a {current_url}. Vuelvo a la página esperada: {expected_url}")
        driver.get(expected_url)
        time.sleep(random.uniform(2, 4))
        wait_for_ready_page(driver)

def scrape_argenprop(start_url, pages_limit, orden_masnuevos=True, origin='Argenprop'):
    """Scrapea Argenprop a partir de `start_url` y devuelve un DataFrame con resultados."""
    driver = webdriver.Chrome(options=chrome_options)
    rows_local = []
    page_local = 1
    url_actual_local = start_url

    # Asegurar orden si es necesario
    if orden_masnuevos and "orden-masnuevos" not in url_actual_local:
        sep = '&' if '?' in url_actual_local else '?'
        url_actual_local = url_actual_local + sep + 'orden-masnuevos'

    while True:
        if pages_limit and page_local > pages_limit:
            print(f"Límite de páginas alcanzado ({pages_limit}). Deteniendo.")
            break

        print(f"\n{'='*60}")
        print(f"Procesando página {page_local}: {url_actual_local}")
        print(f"{'='*60}")

        driver.get(url_actual_local)
        time.sleep(random.uniform(3, 6))

        wait_for_ready_page(driver)
        ensure_expected_url(driver, url_actual_local)

        html_code = driver.page_source
        soup = BeautifulSoup(html_code, "lxml")
        all_houses = soup.find_all("div", class_="listing__item")

        print(f"Encontrados {len(all_houses)} departamentos en esta página")
        print(f"URL realmente scrapeada: {driver.current_url}")

        if not all_houses:
            print("No se encontraron departamentos. Fin de la paginación.")
            break

        for house in all_houses:
            datos = house.find("a", class_="card")
            if not datos:
                continue

            html = "https://www.argenprop.com" + datos.get("href", "")
            dormitorios = datos.get("dormitorios", "")
            monto = datos.get("montooperacion", "")

            expensas_tag = datos.find("span", class_="card__expenses")
            expensas = expensas_tag.get("title", "") if expensas_tag else ""

            direccion_tag = datos.find("p", class_="card__address")
            direccion = direccion_tag.get_text(strip=True) if direccion_tag else ""

            titulo_tag = datos.find("p", class_="card__title--primary")
            titulo = titulo_tag.get_text(strip=True) if titulo_tag else ""

            superficie_icono = datos.find("i", class_="basico1-icon-superficie_cubierta")
            superficie_li = superficie_icono.find_parent("li") if superficie_icono else None
            superficie_tag = superficie_li.find("span") if superficie_li else None
            metros_cubiertos = superficie_tag.get_text(" ", strip=True) if superficie_tag else ""

            antiguedad_icono = datos.find("i", class_="basico1-icon-antiguedad")
            antiguedad_li = antiguedad_icono.find_parent("li") if antiguedad_icono else None
            antiguedad_tag = antiguedad_li.find("span") if antiguedad_li else None
            antiguedad = antiguedad_tag.get_text(" ", strip=True) if antiguedad_tag else ""

            descripcion_tag = datos.find("h2", class_="card__title")
            descripcion = descripcion_tag.get_text(strip=True) if descripcion_tag else ""

            currency_tag = datos.find("span", class_="card__currency")
            currency = currency_tag.get_text(strip=True) if currency_tag else ""

            rows_local.append(
                {
                    'url_scraped': url_actual_local,
                    'titulo': titulo,
                    'descripcion': descripcion,
                    'direccion': direccion,
                    'currency': currency,
                    'monto': monto,
                    'expensas': expensas,
                    'dormitorios': dormitorios,
                    'metros_cubiertos': metros_cubiertos,
                    'antiguedad': antiguedad,
                    'pagina': page_local,
                    'scrape_dt': scrape_dt,
                    'link': html,
                    'origen': origin,
                }
            )

        # Paginación
        boton_siguiente = soup.find("li", class_="pagination__page-next pagination__page")
        href_siguiente = None
        if boton_siguiente:
            span = boton_siguiente.find("span", attrs={"data-link-href": True})
            if span:
                href_siguiente = span.get("data-link-href")
                print(f"Botón 'Siguiente' encontrado. Navegando a la próxima página...")

        if href_siguiente:
            print(f"Próxima URL detectada: {'https://www.argenprop.com' + href_siguiente}")
            url_actual_local = "https://www.argenprop.com" + href_siguiente
            page_local += 1
            time.sleep(random.uniform(2, 4))
        else:
            print("No hay más páginas. Fin de la paginación.")
            break

    driver.quit()
    return pd.DataFrame(rows_local)


def load_databricks(df):
    """Sube DataFrame directamente a Databricks (sin guardar en disco)"""
    
    print("🔄 Subiendo a Databricks...")
    print(f"📍 Host: {DATABRICKS_HOST}")
    print(f"📁 Volume: {VOLUME_PATH}")
    print()
    
    filename = f"argenprop_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    # ✅ Convertir DataFrame a CSV en MEMORIA (no en disco)
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    csv_bytes = csv_buffer.getvalue().encode('utf-8')  # Convertir a bytes
    
    # Upload directo desde memoria
    url = f"{DATABRICKS_HOST}/api/2.0/fs/files{VOLUME_PATH}/{filename}"
    headers = {"Authorization": f"Bearer {DATABRICKS_TOKEN}"}
    
    try:
        response = requests.put(
            url, 
            headers=headers, 
            data=csv_bytes,  # ✅ Bytes directos desde memoria
            verify=False
        )
        
        print(f"📡 Status Code: {response.status_code}")
        
        if response.status_code in [200, 204]:
            print(f"✅ CONEXIÓN EXITOSA ({response.status_code})")
            print(f"📁 Archivo subido: {filename}")
            print(f"📊 Registros: {len(df)}")
        else:
            print(f"❌ ERROR: {response.status_code}")
            print(f"Respuesta: {response.text}")
    
    except Exception as e:
        print(f"❌ ERROR: {e}")



if __name__ == "__main__":
    
    df = scrape_argenprop(url_to_scrap, pages_limit, orden_masnuevos, origin='Argenprop')
    load_databricks(df)

    

