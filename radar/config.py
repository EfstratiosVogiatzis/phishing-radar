import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("RADAR_DATA", BASE / "data"))
DATA.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "radar.db"
GEO_PATH = DATA / "dbip-country-lite.mmdb"
TZ = "Europe/Zurich"
USER_AGENT = "PhishingRadarEuropa/1.0 (passive research project)"
MAX_RESOLVE_PER_RUN = 1500

# active_list: Feed listet nur aktuell aktive Seiten (daraus wird die Lebensdauer genähert)
# first_run_baseline: erster Lauf zählt als Ausgangsbasis, nicht als "neu heute"
FEEDS = [
    {"name": "OpenPhish", "url": "https://openphish.com/feed.txt",
     "active_list": True, "first_run_baseline": True},
    {"name": "Phishing.Database",
     "url": "https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-links-NEW-today.txt",
     "active_list": False, "first_run_baseline": False},
]

# Code: (Name, Länder-Domainendung)
COUNTRIES = {
    "AL": ("Albanien", "al"), "AT": ("Österreich", "at"), "BA": ("Bosnien und Herzegowina", "ba"),
    "BE": ("Belgien", "be"), "BG": ("Bulgarien", "bg"), "CH": ("Schweiz", "ch"),
    "CY": ("Zypern", "cy"), "CZ": ("Tschechien", "cz"), "DE": ("Deutschland", "de"),
    "DK": ("Dänemark", "dk"), "EE": ("Estland", "ee"), "ES": ("Spanien", "es"),
    "FI": ("Finnland", "fi"), "FR": ("Frankreich", "fr"), "GB": ("Grossbritannien", "uk"),
    "GR": ("Griechenland", "gr"), "HR": ("Kroatien", "hr"), "HU": ("Ungarn", "hu"),
    "IE": ("Irland", "ie"), "IT": ("Italien", "it"), "LT": ("Litauen", "lt"),
    "LU": ("Luxemburg", "lu"), "LV": ("Lettland", "lv"), "MD": ("Moldau", "md"),
    "ME": ("Montenegro", "me"), "MK": ("Nordmazedonien", "mk"), "NL": ("Niederlande", "nl"),
    "NO": ("Norwegen", "no"), "PL": ("Polen", "pl"), "PT": ("Portugal", "pt"),
    "RO": ("Rumänien", "ro"), "RS": ("Serbien", "rs"), "SE": ("Schweden", "se"),
    "SI": ("Slowenien", "si"), "SK": ("Slowakei", "sk"), "XK": ("Kosovo", ""),
}
# .me und .md werden oft als Wortspiel-Domains genutzt, daher nie allein zur Zuordnung
TLD2CC = {t: c for c, (_, t) in COUNTRIES.items() if t and t not in ("me", "md")}
TLD2CC["gb"] = "GB"

# Format: Land|Marke|starke Schlüsselwörter|schwache Schlüsselwörter (zählen nur mit passender Länderendung)
_BRANDS = """
CH|Post|swisspost|post,paket
CH|SBB|sbb|
CH|TWINT|twint|
CH|PostFinance|postfinance|
CH|UBS||ubs
CH|Raiffeisen|raiffeisen|
CH|ZKB||zkb
CH|Swisscom|swisscom|
CH|Helsana|helsana|
CH|Sanitas|sanitas|
CH|CSS Versicherung||css
CH|Migros|migros|
CH|Steuerverwaltung|estv|steuern
DE|Deutsche Post|deutschepost|post
DE|Sparkasse|sparkasse|
DE|Volksbank|volksbank|
DE|Postbank|postbank|
DE|Deutsche Bank|deutschebank|
DE|Commerzbank|commerzbank|
DE|Telekom|telekom|
DE|ELSTER|elster|
DE|Bundesagentur für Arbeit|arbeitsagentur|
FR|La Poste|laposte|
FR|Colissimo|colissimo|
FR|Chronopost|chronopost|
FR|Ameli|ameli|
FR|Impots.gouv|impots|
FR|CAF||caf
FR|Orange||orange
FR|SNCF|sncf|
FR|Crédit Agricole|creditagricole|
FR|BNP Paribas|bnpparibas|
FR|France Travail|francetravail|
IT|Poste Italiane|posteitaliane|poste
IT|INPS|inps|
IT|Agenzia delle Entrate|agenziaentrate|
IT|Intesa Sanpaolo|intesasanpaolo|intesa
IT|UniCredit|unicredit|
IT|TIM||tim
IT|Enel|enel|
IT|BRT||brt
AT|Post AT||post
AT|ÖBB|oebb|
AT|FinanzOnline|finanzonline|
AT|Erste Bank|erstebank|
AT|Bank Austria|bankaustria|
AT|A1||a1
AT|Raiffeisen AT|raiffeisen|
GB|Royal Mail|royalmail|
GB|HMRC|hmrc|
GB|Evri|evri|
GB|NatWest|natwest|
GB|Barclays|barclays|
GB|Lloyds|lloydsbank|lloyds
GB|DVLA|dvla|
GB|NHS||nhs
ES|Correos|correos|
ES|CaixaBank|caixabank|
ES|BBVA|bbva|
ES|Santander|santander|
ES|Agencia Tributaria|agenciatributaria|aeat
ES|DGT||dgt
NL|PostNL|postnl|
NL|ING||ing
NL|Rabobank|rabobank|
NL|ABN AMRO|abnamro|
NL|bol.com||bol
NL|DigiD|digid|
NL|Belastingdienst|belastingdienst|
BE|bpost|bpost|
BE|KBC|kbc|
BE|Belfius|belfius|
BE|Proximus|proximus|
BE|itsme|itsme|
PL|InPost|inpost|
PL|PKO Bank Polski|pkobp|pko
PL|mBank|mbank|
PL|Poczta Polska|pocztapolska|
SE|Swish|swish|
SE|BankID|bankid|
NO|Posten|posten|
NO|Vipps|vipps|
NO|DNB||dnb
DK|MitID|mitid|
DK|Danske Bank|danskebank|
DK|Nets||nets
FI|Posti|posti|
FI|Kela|kela|
IE|An Post|anpost|
IE|AIB||aib
IE|Bank of Ireland|bankofireland|
PT|CTT||ctt
PT|Millennium bcp|millenniumbcp|
PT|Portal das Finanças|portaldasfinancas|
CZ|Česká pošta|ceskaposta|
CZ|Česká spořitelna|csas,ceskasporitelna|
CZ|ČSOB|csob|
HU|Magyar Posta|magyarposta|
HU|OTP||otp
RO|Poșta Română|postaromana|
RO|Banca Transilvania|bancatransilvania|
RO|Fan Courier|fancourier|
RO|Cargus|cargus|
GR|ELTA|elta|
GR|Piraeus Bank|piraeusbank|
GR|Eurobank|eurobank|
GR|ACS||acs
"""

BRANDS = []
for _l in _BRANDS.strip().splitlines():
    cc, name, strong, weak = _l.split("|")
    BRANDS.append((cc, name, [k for k in strong.split(",") if k], [k for k in weak.split(",") if k]))

# Internationale Marken: Land nur über die Länderendung der Domain
GLOBAL = {
    "paypal": "PayPal", "amazon": "Amazon", "netflix": "Netflix", "apple": "Apple",
    "microsoft": "Microsoft", "outlook": "Outlook", "office365": "Microsoft 365", "google": "Google",
    "facebook": "Facebook", "instagram": "Instagram", "whatsapp": "WhatsApp", "dhl": "DHL",
    "ups": "UPS", "fedex": "FedEx", "dpd": "DPD", "gls": "GLS", "hermes": "Hermes", "visa": "Visa",
    "mastercard": "Mastercard", "booking": "Booking.com", "linkedin": "LinkedIn", "adobe": "Adobe",
    "docusign": "DocuSign", "wetransfer": "WeTransfer", "spotify": "Spotify", "telegram": "Telegram",
    "revolut": "Revolut", "coinbase": "Coinbase", "binance": "Binance", "postnord": "PostNord",
    "nordea": "Nordea", "klarna": "Klarna",
}

# Grosse Plattformen: Domainzählung dort nicht aussagekräftig
IGNORE_SUFFIXES = (
    "google.com", "googleusercontent.com", "forms.gle", "bit.ly", "t.co", "tinyurl.com",
    "github.com", "github.io", "githubusercontent.com", "pages.dev", "workers.dev",
    "weebly.com", "wixsite.com", "blogspot.com", "firebaseapp.com", "web.app",
    "vercel.app", "netlify.app", "herokuapp.com", "glitch.me", "amazonaws.com",
    "azurewebsites.net", "cloudfront.net", "wordpress.com", "notion.site", "canva.com",
)


def brand_count(cc):
    return sum(1 for b in BRANDS if b[0] == cc) + len(GLOBAL)

# Zusätzliche Feeds: RADAR_EXTRA_FEEDS="Name=https://url/liste.txt,Name2=https://..."
for _p in filter(None, os.environ.get("RADAR_EXTRA_FEEDS", "").split(",")):
    _n, _u = _p.split("=", 1)
    FEEDS.append({"name": _n.strip(), "url": _u.strip(), "active_list": False, "first_run_baseline": True})

# --- Zertifikats-Transparenz (CT) ---
CT_SOURCE = "CT-Logs (crt.sh)"
CT_PER_RUN = int(os.environ.get("RADAR_CT_PER_RUN", "8"))   # Markenbegriffe pro Lauf
CT_MAX_SECONDS = 240
CT_MAX_BYTES = 15 * 1024 * 1024
# Begriffe mit zu vielen legitimen Treffern (regionale Banken, Tochterfirmen, Konzerne)
CT_EXCLUDE = {"sparkasse", "volksbank", "raiffeisen", "santander", "danskebank",
              "bankaustria", "erstebank", "telekom", "migros"}
PHISHY = set("""login konto account secure sicher sicherheit verify verifizierung update support paket
tracking zustellung mahnung rueckerstattung refund payment pay bank ebanking kunden service online portal
help hilfe sendung lieferung rechnung steuer steuern gutschrift bonus pruefung bestaetigen confirm colis
suivi remboursement compte connexion verification pagamento rimborso spedizione accesso id my mein cloud""".split())
