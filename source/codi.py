from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import time
import re
import csv

# --- Configuració de Chrome per Codespaces ---
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")  # mode headless modern
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-software-rasterizer")
options.add_argument("--window-size=1920,1080")
options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
)

# --- Inicialitzar driver ---
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
driver.get("https://guia.barcelona.cat/ca/llistat?tipuscerca=agenda")

# --- Acceptar cookies ---
def accept_cookies():
    try:
        WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.ID, "CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll"))
        )
        accept_button = driver.find_element(By.ID, "CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll")
        driver.execute_script("arguments[0].scrollIntoView(true);", accept_button)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", accept_button)
        print("Botó 'Acceptar totes les cookies' clicat correctament.")
        time.sleep(2)
    except Exception as e:
        print("No s'ha pogut clicar el botó de cookies:", e)

accept_cookies()

# --- Esperar elements i fer scroll per carregar tot ---
wait = WebDriverWait(driver, 30)
try:
    wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#llistat-resultats .item")))
    print("Elements de l'agenda trobats correctament.")
except Exception as e:
    print("Error: no s'han trobat elements després d'esperar:", e)
    driver.quit()
    raise

# Scroll infinit per carregar més resultats si cal
last_height = driver.execute_script("return document.body.scrollHeight")
while True:
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2)
    new_height = driver.execute_script("return document.body.scrollHeight")
    if new_height == last_height:
        break
    last_height = new_height

# --- Extreure dades ---
elements = driver.find_elements(By.CSS_SELECTOR, "#llistat-resultats .item")
data = []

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

        # Neteja títol i descripció
        title = title.replace('‘', "'").replace('’', "'")
        desc = desc.replace('‘', "'").replace('’', "'")
        data.append({
            "Títol": title,
            "Descripció": desc,
            "Lloc": where,
            "Data": when,
            "Adreça": addr,
            "Barri": barri,
            "Enllaç": link
        })
    except Exception as e:
        print("Error amb un element:", e)
        continue

# --- Desa CSV amb totes les cadenes escapades ---
df = pd.DataFrame(data)
df.to_csv("dataset/dades.csv", index=False, encoding="utf-8-sig",
          quoting=csv.QUOTE_ALL, quotechar='"')

print(f"S'han desat {len(df)} activitats a 'agenda_barcelona_format.csv'.")

driver.quit()

