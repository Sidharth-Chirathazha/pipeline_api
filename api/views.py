from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from .utils import (
    get_opportunities,
    fetch_contacts_using_search,
    get_custom_field_name,
    format_date_field
)

# ---- Section field name definitions ----
GENERAL_FIELDS = ["Best Form of Contact", "Pronouns:", "Salutation:", "Case Type"]
INCIDENT_FIELDS = ["Date of Incident", "Amount", "Police Investigated", "Vehicle Location", "Witness 1 Name", "Witness 1 Phone", "Location", "Incident Notes"]
INJURY_FIELDS = ["Hospital/Emergency Name", "Hospital/EmergencyDates", "Hospital-In Patient", "Taken by Ambulance", "Prior Injuries", "Follow-Up Treatment"]
EMPLOYMENT_FIELDS = ["Employer", "Address (EI)", "City (EI)", "State (EI)", "Days Missed", "Returned to Work", "Wage", "Hrs/Wk"]
INSURANCE_FIELDS = ["Insurance #1", "Insurance Amount", "Defendant #1", "Defendant #2", "Group Health Insurance", "Policy No", "Lost Wage Claim", "Plaintiff’s Auto Insurance", "Contacted by Defendant’s Insurance", "Offer Made", "Medicare", "Liability ONLY", "Med Pay", "Medicaid"]

# Convert to lowercase sets for quick matching
FIELD_SECTIONS = {
    "generalInfo": {f.lower().strip() for f in GENERAL_FIELDS},
    "incidentDetails": {f.lower().strip() for f in INCIDENT_FIELDS},
    "injuryDetails": {f.lower().strip() for f in INJURY_FIELDS},
    "employmentDetails": {f.lower().strip() for f in EMPLOYMENT_FIELDS},
    "insuranceInfo": {f.lower().strip() for f in INSURANCE_FIELDS},
}


@api_view(['POST'])
def get_opportunity_data(request):
    email = request.data.get("email")
    phone = request.data.get("phone")

    if not email and not phone:
        return Response({"error": "Email or phone number is required"}, status=status.HTTP_400_BAD_REQUEST)

    contact = fetch_contacts_using_search(email=email, phone=phone)
    if not contact:
        return Response({"error": "Contact not found"}, status=status.HTTP_404_NOT_FOUND)

    contact_id = contact["id"]
    opportunities = get_opportunities(contact_id, settings.PIPELINE_ID)
    if not opportunities:
        return Response({"error": "No opportunity found for this contact"}, status=status.HTTP_404_NOT_FOUND)

    # Pick the most recent opportunity
    opportunity = sorted(opportunities, key=lambda o: o.get("createdAt", ""), reverse=True)[0]

    # ---- General Info (static fields) ----
    general_info = {
        "firstName": contact.get("firstName", ""),
        "lastName": contact.get("lastName", ""),
        "email": contact.get("email", ""),
        "phone": contact.get("phone", ""),
        "address": contact.get("address1", ""),
        "dateOfBirth": format_date_field(contact.get("dateOfBirth", "")),
        "city": contact.get("city", ""),
        "state": contact.get("state", ""),
        "zipCode": contact.get("postalCode", ""),
    }

    # ---- Initialize section data ----
    structured_fields = {
        "generalInfo": general_info.copy(),
        "incidentDetails": {},
        "injuryDetails": {},
        "employmentDetails": {},
        "insuranceInfo": {},
        "unmatchedFields": {},  # fallback
    }

    # ---- Combine contact + opportunity custom fields ----
    all_custom_fields = opportunity.get("customFields", []) + contact.get("customFields", [])

    for cf in all_custom_fields:
        name = get_custom_field_name(cf["id"])
        name_lower = name.lower().strip()

        # Try different value keys
        if "fieldValueDate" in cf:
            value = format_date_field(cf["fieldValueDate"])
        elif "fieldValueString" in cf:
            value = cf["fieldValueString"]
        elif "fieldValueBool" in cf:
            value = cf["fieldValueBool"]
        elif "fieldValueNumber" in cf:
            value = cf["fieldValueNumber"]
        else:
            value = cf.get("value", "")

        # Find which section it belongs to
        added = False
        for section, field_set in FIELD_SECTIONS.items():
            if name_lower in field_set:
                structured_fields[section][name] = value
                added = True
                break

        if not added:
            structured_fields["unmatchedFields"][name] = value

    return Response(structured_fields, status=status.HTTP_200_OK)
