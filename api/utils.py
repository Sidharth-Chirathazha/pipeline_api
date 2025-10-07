import requests
from django.conf import settings
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


GHL_BASE_URL = "https://services.leadconnectorhq.com"


def format_date_field(value):
    """Convert milliseconds or ISO strings into 'YYYY-MM-DD'."""
    if isinstance(value, (int, float)):  # epoch timestamp (ms)
        try:
            dt = datetime.fromtimestamp(value / 1000, tz=timezone.utc)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return value
    elif isinstance(value, str):
        return value
    return ""


# ---- Search opportunities for a contact ----
def get_opportunities(contact_id, pipeline_id=None):
    if not contact_id:
        return []

    headers = {
        "Authorization": f"Bearer {settings.GHL_PRIVATE_API_KEY}",
        "Version": "2021-07-28",
        "Content-Type": "application/json",
        "Accept": "application/json"
    
    }
    params = {"location_id": settings.GHL_LOCATION_ID, "contact_id": contact_id, }

    url = f"{GHL_BASE_URL}/opportunities/search"

    try:
        res = requests.get(url, params=params, headers=headers, timeout=10)
        if res.status_code != 200:
            print(f"GHL API error {res.status_code}: {res.text}")
            return []
        data = res.json()
    except requests.RequestException as e:
        print(f"Request failed: {str(e)}")
        return []
    except ValueError:
        print("Invalid JSON response from GHL API.")
        return []

    return data.get("opportunities", [])




def fetch_contacts_using_search(email=None, phone=None):

    url = f"{GHL_BASE_URL}/contacts/search"

    headers = {
        "Authorization": f"Bearer {settings.GHL_PRIVATE_API_KEY}",
        "Version": "2021-07-28",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    filters = []
    if email and email != "":
         filters.append({
            "field":"email",
            "operator":"eq",
            "value": email.strip()
            })
    elif phone and phone != "":
       
        value = phone.strip()  
        
        if len(value) == 10 and not value.startswith(("+", "1")):
            value = f"+1{value}"
        
        elif len(value) == 11 and value.startswith("1"):
            value = f"+{value}"
        
            
        filters.append({
            "field": "phone",
            "operator": "eq",
            "value": value
        })
        
    payload = {
        "locationId":settings.GHL_LOCATION_ID,
        "pageLimit": 20,
        "filters": filters
    }
    if not filters:
        raise ValueError("No valid filters found for search request")
    
    all_contacts = []
    page = 1
    try:
        while True:
            payload["page"] = page
            # print(f"Payload for Page {page}: {payload}")
        
            response = requests.post(url, json=payload, headers=headers)
            # print(response.json())
            response.raise_for_status()
            data = response.json()


            contacts = data.get('contacts')
            if not contacts:
                logger.info(f"No contacts found for page {page} with filters: {filters}")
                break

            all_contacts.extend(contacts)

            total = data.get("total", 0)
            if page * 20 >= total:
                break

            page += 1
        print(f"Contact : {all_contacts[0] if all_contacts else 'None'}")
        return all_contacts[0] if all_contacts else None

    except requests.exceptions.RequestException as e:
        if e.response is not None:
            logger.error(f"API Error: {e.response.status_code} - {e.response.text}")
            return {"error": f"API Error: {e.response.status_code} - {e.response.text}"}
        else:
                logger.error(f"API Error: {e}")
                return {"error": str(e)}
        

        
_custom_field_cache = {}

def get_custom_field_name(field_id):
    """
    Fetch custom field metadata by id and return its 'name'.
    Uses a small in-memory cache to avoid duplicate calls.
    Returns fallback "Unknown (id)" if anything fails.
    """
    print(f"Fetching custom field name for ID: {field_id}")
    if not field_id:
        return f"Unknown ({field_id})"

 
    if field_id in _custom_field_cache:
        return _custom_field_cache[field_id]

    url = (
        f"{GHL_BASE_URL}/locations/{settings.GHL_LOCATION_ID}/customFields/{field_id}"
    )

    headers = {
        "Authorization": f"Bearer {settings.GHL_PRIVATE_API_KEY}",
        "Version": "2021-07-28",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    try:
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code == 200:
            body = res.json()
            
            name = body.get("customField", {}).get("name")
            if name:
                _custom_field_cache[field_id] = name
                return name

        print(f"Get custom field failed ({res.status_code}): {res.text}")
    except requests.RequestException as e:
        print(f"RequestException when fetching custom field {field_id}: {e}")

    return f"Unknown ({field_id})"