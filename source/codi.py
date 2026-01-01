from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import time
import re
import csv

# Configuració de Chrome per Codespaces 
options = webdriver.ChromeOptions()
options.add_argument("--headless=new") 
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-software-rasterizer")
options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
)

# Inicialitzar driver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
driver.get("https://guia.barcelona.cat/ca/llistat?tipuscerca=agenda")

# Acceptar cookies
def accept_cookies():
    try:
        # Espera que el botó aparegui
        accept_button = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located(
                (By.XPATH, "//button[contains(text(),'Acceptar totes les cookies') or contains(text(),'Acceptar cookies')]")
            )
        )
        # Scroll i click 
        driver.execute_script("arguments[0].scrollIntoView(true);", accept_button)
        time.sleep(0.5)
        driver.execute_script("arguments[0].click();", accept_button)
        print("Botó de cookies clicat correctament.")
        time.sleep(1)
    except Exception as e:
        print("No s'ha pogut clicar el botó de cookies:", e)
accept_cookies()

# Esperar elements i fer scroll per carregar tot
wait = WebDriverWait(driver, 30)
try:
    wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#llistat-resultats .item")))
    print("Elements de l'agenda trobats correctament.")
except Exception as e:
    print("Error: no s'han trobat elements després d'esperar:", e)
    driver.quit()
    raise

# Scroll infinit + clicar "Consulta més resultats" 
max_clicks = 6  # nombre màxim de vegades que clicarà el botó
click_count = 0

while click_count < max_clicks:
    last_height = driver.execute_script("return document.body.scrollHeight")
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2)  # espera que carreguin elements

    try:
        more_button = driver.find_element(By.XPATH, "//*[contains(text(),'Consulta més resultats')]")
        driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", more_button)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", more_button)
        click_count += 1
        print(f"({click_count}/{max_clicks}) Botó 'Consulta més resultats' clicat")
        time.sleep(3)  # espera després de cada clic
    except Exception:
        print("No s'ha pogut clicar el botó de resultats o no existeix més.")
        break

print(f"S'ha fet clic {click_count} vegades sobre 'Consulta més resultats'.")

# Extreure dades
elements = driver.find_elements(By.CSS_SELECTOR, "#llistat-resultats .item")
data = []

def es_gratuit(text):
    """Classifica si una activitat és gratuïta per a tothom."""
    if not text or pd.isna(text):
        return "No"
    t = text.lower()

    # Si conté símbols d'euro no és gratuït per a tothom
    if "€" in t or "eur" in t or "euros" in t:
        return "No"

    # Si no hi ha euros, buscar si parla de gratuïtat
    paraules_gratuit = [
        "gratuït", "gratuïta", "entrada gratuïta", "entrada gratuita",
        "entrada lliure", "sense cost", "sense pagar", "gratuïtament"
    ]
    for p in paraules_gratuit:
        if re.search(p, t):
            return "Sí"

    return "No"

for el in elements:
    try:
        title = el.find_element(By.CSS_SELECTOR, "h3 a").text.strip()
        link = el.find_element(By.CSS_SELECTOR, "h3 a").get_attribute("href")
        desc = el.find_element(By.CSS_SELECTOR, "p.intro").text.strip() if el.find_elements(By.CSS_SELECTOR, "p.intro") else ""
        when = el.find_element(By.XPATH, ".//dt[contains(text(),'Quan:')]/following-sibling::dd[1]").text.strip()
        where = el.find_element(By.XPATH, ".//dt[contains(text(),'On:')]/following-sibling::dd[1]").text.strip()
        addr_raw = el.find_element(By.XPATH, ".//dt[contains(text(),'Adreça:')]/following-sibling::dd[1]").text.strip()
        
        # Neteja mínima i separació del barri
        addr_clean = re.sub(r'\*+', '', addr_raw).strip()
        match = re.match(r'^(.*?)(?:\s*\((.*?)\))?$', addr_clean)
        if match:
            addr = match.group(1).strip()
            barri = match.group(2).strip() if match.group(2) else ''
        else:
            addr = addr_clean
            barri = ''
        
        # Obrir la pàgina de detall per obtenir el preu
        driver.execute_script("window.open(arguments[0])", link)
        driver.switch_to.window(driver.window_handles[1])

        try:
            wait.until(EC.presence_of_element_located((By.ID, "horari")))
            # Busca la taula de preus
            preu_elements = driver.find_elements(By.XPATH, "//div[@id='horari']//td[@class='content-info'][@column='3']//div")
            if preu_elements:
                preu = preu_elements[0].text.strip()
            else:
                preu = "Desconegut"
        except Exception:
            preu = "Desconegut"

        driver.close()
        driver.switch_to.window(driver.window_handles[0])

        # Neteja títol 
        title = title.replace('‘', "'").replace('’', "'")
        desc = desc.replace('‘', "'").replace('’', "'")
        gratuit = es_gratuit(preu)
        data.append({
            "Titol": title,
            "Descripció": desc,
            "Lloc": where,
            "Data": when,
            "Adreça": addr,
            "Barri": barri,
            "Gratuit": gratuit,
            "Enllaç": link
        })
    except Exception as e:
        print("Error amb un element:", e)
        continue

# Desa CSV amb totes les dades
df = pd.DataFrame(data)
df.to_csv("dataset/dades.csv", index=False, encoding="utf-8-sig",
          quoting=csv.QUOTE_ALL, quotechar='"')

print(f"S'han desat {len(df)} activitats a 'dades.csv'.")

driver.quit()