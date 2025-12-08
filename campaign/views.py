import re 
import csv
import io
import json
import requests
from datetime import datetime # Import datetime for use in step5
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.conf import settings
from django.utils import timezone
from django.core.paginator import Paginator
from .models import *
from django.shortcuts import get_object_or_404




# Assuming your models are imported like this
from .models import Campaign, Recipient, MessageStatus, MessageReply 

WHATSAPP_TOKEN = "EAAQ9qK0rtOYBQIXwZAemnHNpb7C5nHAwxgiXqDadNlOL06QBxFuXcz9JBrb4ZAR5r5QlDuPUi8hB0Uolwt5wJ5XJ1oroAqFJBbzGuHGIYaOWREAvDE4tZBFwP6JZCmUsa4SOBpGzw9Jw11gRe215QvkAzkpGFWC6kdDEmV5iSEqZAQrIXZBWSBZA88Ko3IlcLT0xAsbva1MkSsZCWMH5dXhOoXYKI1SHEJ8ElXZC9Q106KPOhTGAqqPnBAZBATYsxFJbpFvvj6XGQbkViwwAat82PVNTxA"
PHONE_NUMBER_ID = "846890768510988"


def send_whatsapp_message(phone_number, message_text):
    url = f"https://graph.facebook.com/v21.0/846890768510988/messages"

    headers = {
        "Authorization": "Bearer EAAQ9qK0rtOYBQGiOKxN6eiWZB1Dmc3CmdAyN6qLWXleIfMHRZCAJSwlgV3jt99GBN6n6BXpPhQ37cbuO2tTEmV4X7Wp1ZBTplWhAcnrItVOdz3QhOCtPIS6bS2HpVh0XmWRiA1lijSicQZAOfLYKjCZB9RVZAeWZBZC5nBa6zWrlIe4sl4sZB4pl9k9gdUs9PYxHZB7a9ZCVjMTY44TWZBKJXaL5olDV4b0SDLWOjb7ZCrUdVwZBppaV7EpS3CsCgqTZBvZAnJ9O5wHeCweFfEXwof4jmcJ8cwUVcwZDZD",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "text",
        "text": {"body": message_text},
    }

    res = requests.post(url, headers=headers, json=payload)
    return res.json()

# -----------------------------------------------------
# SEND WHATSAPP MESSAGE
# -----------------------------------------------------
def send_message(number, message, image_url=None):
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    # ... (whatsapp logic remains the same)
    if image_url:
        payload = {
            "messaging_product": "whatsapp",
            "to": number,
            "type": "image",
            "image": {
                "link": image_url,
                "caption": message,
            },
        }
    else:
        payload = {
            "messaging_product": "whatsapp",
            "to": number,
            "type": "text",
            "text": {"body": message},
        }

    response = requests.post(WHATSAPP_TOKEN, json=payload, headers=headers)
    try:
        return response.json().get("messages", [{}])[0].get("id")
    except Exception:
        return None


def dashboard(request):
    campaigns = Campaign.objects.all().order_by('-created_at')[:10]  # last 10 campaigns
    # ... (stats logic remains the same)
    total_campaigns = Campaign.objects.count()
    total_sent = Recipient.objects.count()
    total_replies = MessageReply.objects.count()

    response_rate = 0
    if total_sent > 0:
        response_rate = round((total_replies / total_sent) * 100, 2)

    return render(request, "dashboard.html", {
        "campaigns": campaigns,
        "total_campaigns": total_campaigns,
        "total_sent": total_sent,
        "total_replies": total_replies,
        "response_rate": response_rate,
    })

# The create_campaign function is removed here.

# -----------------------------------------------------
# VIEW ALL CAMPAIGNS
# -----------------------------------------------------
def campaign_list(request):
    campaigns = Campaign.objects.all().order_by('-created_at')

    # GET parameters
    search = request.GET.get('search', '')
    status = request.GET.get('status', '')
    
    # Check if this is a refresh (you might need to use sessions for this)
    is_refresh = request.META.get('HTTP_CACHE_CONTROL') == 'max-age=0'
    
    # Only apply filters if it's not a refresh or if filters are explicitly set
    if search and not is_refresh:
        campaigns = campaigns.filter(campaign_name__icontains=search)
    
    if status and not is_refresh:
        campaigns = campaigns.filter(status=status)

    # Pagination
    paginator = Paginator(campaigns, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        "campaigns": page_obj,
        "search_query": search if not is_refresh else '',
        "status_query": status if not is_refresh else ''
    }
    return render(request, "campaign_list.html", context)


# -----------------------------------------------------
# VIEW USER REPLIES
# -----------------------------------------------------
def view_replies(request):
    replies = MessageReply.objects.all().order_by("-timestamp")
    return render(request, "replies.html", {"replies": replies})


# -----------------------------------------------------
# WHATSAPP WEBHOOK
# -----------------------------------------------------
def whatsapp_webhook(request):
    if request.method == "GET":
        verify_token = "my_token"
        if request.GET.get("hub.verify_token") == verify_token:
            return JsonResponse(request.GET.get("hub.challenge"), safe=False)
        return JsonResponse("Invalid token", safe=False)

    if request.method == "POST":
        data = json.loads(request.body.decode("utf-8"))
        # ... (webhook logic remains the same)
        try:
            entry = data["entry"][0]["changes"][0]["value"]

            # ------------------- RECEIVED REPLY -------------------
            if "messages" in entry:
                msg = entry["messages"][0]
                wa_id = msg["from"]

                if "text" in msg:
                    message_body = msg["text"]["body"]

                    MessageReply.objects.create(
                        wa_id=wa_id,
                        message_body=message_body
                    )

            # ------------------- STATUS UPDATE -------------------
            if "statuses" in entry:
                status_data = entry["statuses"][0]

                MessageStatus.objects.create(
                    message_id=status_data["id"],
                    recipient_id=status_data["recipient_id"],
                    status=status_data["status"],
                    error_code=status_data.get("errors", [{}])[0].get("code"),
                    error_message=status_data.get("errors", [{}])[0].get("title")
                )

        except Exception as e:
            print("Webhook error:", e)

        return JsonResponse({"status": "success"})

    return JsonResponse({"message": "ok"})


# Removed campaign_target_audience since step2 handles this view.


# -----------------------------------------------------
# 5-STEP CAMPAIGN WIZARD
# Data is stored in the session until final confirmation.
# -----------------------------------------------------

WIZARD_SESSION_KEY = "campaign_wizard"


def _get_wizard_data(request):
    """
    Helper to read current wizard data from the session.
    """
    return request.session.get(WIZARD_SESSION_KEY, {})


def _set_wizard_data(request, data):
    """
    Helper to persist wizard data back into the session.
    """
    request.session[WIZARD_SESSION_KEY] = data
    request.session.modified = True


def step1(request):
    """
    Step 1 – Campaign details (name, sender number, description).
    """
    wizard = _get_wizard_data(request)
    step1_data = wizard.get("step1", {})

    if request.method == "POST":
        campaign_name = request.POST.get("campaign_name", "").strip()
        sender_number = request.POST.get("phone_number", "").strip()
        description = request.POST.get("description", "").strip()

        wizard["step1"] = {
            "campaign_name": campaign_name,
            "sender_number": sender_number,
            "description": description,
        }
        _set_wizard_data(request, wizard)

        return redirect("campaign_step2")

    context = {
        "campaign_name": step1_data.get("campaign_name", ""),
        "sender_number": step1_data.get("sender_number", ""),
        "description": step1_data.get("description", ""),
    }
     # Re-use existing step 1 template
    return render(request, "create_campaign.html", context)

def step2(request):
    """
    Step 2 – Target audience (CSV upload + manual numbers).
    """
    wizard = _get_wizard_data(request)
    step2_data = wizard.get("step2", {})

    if request.method == "POST":
        manual_numbers = request.POST.getlist("phone_number[]")
        csv_data_json = request.POST.get("csv_data_json", "").strip()

        phone_numbers = []
        full_audience_data = []
        audience_source = "manual"
        extraction_stats = {"found": 0, "missing": 0, "columns": []}

        # Process manual numbers
        for num in manual_numbers:
            if num and num.strip():
                cleaned_num = num.strip()
                phone_numbers.append(cleaned_num)
                full_audience_data.append({"phone_number": cleaned_num})

        # Process CSV data from client-side JSON
        if csv_data_json:
            audience_source = "csv"
            try:
                parsed = json.loads(csv_data_json)
                csv_rows = parsed.get("data", []) if isinstance(parsed, dict) else parsed

                if csv_rows:
                    # Get column names for debugging
                    first_row = csv_rows[0]
                    extraction_stats["columns"] = list(first_row.keys()) if first_row else []
                    print(f"📊 CSV Columns found: {extraction_stats['columns']}")

                for raw_row in csv_rows:
                    cleaned = {}
                    for key, val in raw_row.items():
                        if key is None:
                            continue
                        k = str(key).strip()
                        v = "" if val is None else str(val).strip()
                        cleaned[k] = v

                    # Extract phone number with enhanced function
                    phone = extract_phone_number(cleaned)
                    
                    if phone:
                        phone_numbers.append(phone)
                        extraction_stats["found"] += 1
                    else:
                        extraction_stats["missing"] += 1
                    
                    full_audience_data.append(cleaned)

                print(f"📊 Phone extraction stats: {extraction_stats}")

            except (json.JSONDecodeError, TypeError) as e:
                print("step2: failed to parse csv_data_json:", e)

        else:
            # Fallback: server-side file parse
            csv_file = request.FILES.get("csv_file")
            if csv_file:
                audience_source = "csv"
                try:
                    decoded = csv_file.read().decode('utf-8')
                    io_string = io.StringIO(decoded)
                    reader = csv.DictReader(io_string)
                    
                    extraction_stats["columns"] = reader.fieldnames or []
                    print(f"📊 Server CSV Columns: {extraction_stats['columns']}")

                    for row in reader:
                        cleaned = {}
                        for key, val in row.items():
                            if key is None:
                                continue
                            k = str(key).strip()
                            v = "" if val is None else str(val).strip()
                            cleaned[k] = v

                        phone = extract_phone_number(cleaned)
                        
                        if phone:
                            phone_numbers.append(phone)
                            extraction_stats["found"] += 1
                        else:
                            extraction_stats["missing"] += 1
                            
                        full_audience_data.append(cleaned)

                    print(f"📊 Server-side extraction stats: {extraction_stats}")

                except Exception as e:
                    print("step2: server-side csv parse failed:", e)

        # Remove duplicates and normalize
        unique_phone_numbers = list({p.strip() for p in phone_numbers if p and p.strip()})

        # Save to wizard
        wizard["step2"] = {
            "phone_numbers": unique_phone_numbers,
            "full_audience_data": full_audience_data,
            "audience_source": audience_source,
            "audience_count": len(unique_phone_numbers),
            "extraction_stats": extraction_stats,  # For debugging
        }
        _set_wizard_data(request, wizard)

        print(f"✅ Step 2 Complete - Found {len(unique_phone_numbers)} unique phone numbers")
        print(f"✅ Source: {audience_source}, Rows processed: {len(full_audience_data)}")

        return redirect("campaign_step3")

    # GET request
    context = {
        "phone_numbers": step2_data.get("phone_numbers", []),
        "audience_source": step2_data.get("audience_source", ""),
        "audience_count": step2_data.get("audience_count", 0),
    }
    return render(request, "campaign_target_audience.html", context)


def extract_phone_number(row_data):
    """
    Extract phone number from row data using comprehensive field name matching
    Handles various naming conventions and cases
    """
    if not row_data:
        return None
    
    # Convert all keys to lowercase for case-insensitive matching
    lower_row = {str(k).lower().strip(): str(v).strip() for k, v in row_data.items() if k is not None and v is not None}
    
    # Comprehensive list of possible phone number field names
    phone_field_patterns = [
        # Primary patterns
        'phone', 'mobile', 'number', 'contact',
        # Combined patterns
        'phonenumber', 'phone_number', 'phone-number', 'phonenum',
        'mobilenumber', 'mobile_number', 'mobile-number',
        'contactnumber', 'contact_number', 'contact-number',
        'telephone', 'tel', 'cell', 'cellphone',
        # WhatsApp specific
        'whatsapp', 'wa_number', 'wanumber', 'whatsapp_number',
        # Technical names
        'msisdn', 'dial', 'call',
        # Short forms
        'num', 'mob', 'ph', 'cel',
        # With spaces/variations
        'phone no', 'mobile no', 'contact no',
        'phoneNo', 'mobileNo', 'contactNo',
        # International formats
        'phone_code', 'country_code',
        # Common misspellings
        'phon', 'mibile', 'moble', 'contct',
        # Language variations
        'telefono', 'telefone', 'handphone', 'hp'
    ]
    
    # First pass: exact matches with common patterns
    for pattern in phone_field_patterns:
        if pattern in lower_row and lower_row[pattern]:
            phone = lower_row[pattern]
            if is_valid_phone(phone):
                return phone
    
    # Second pass: partial matches (field contains phone-related words)
    for key, value in lower_row.items():
        if any(phone_word in key for phone_word in ['phone', 'mobile', 'number', 'contact', 'tel', 'cell', 'whatsapp']) and value:
            if is_valid_phone(value):
                return value
    
    # Third pass: look for any field that might contain a phone number
    for key, value in lower_row.items():
        if value and looks_like_phone_number(value):
            return value
    
    return None

def is_valid_phone(phone_str):
    """
    Basic phone number validation
    """
    if not phone_str or not isinstance(phone_str, str):
        return False
    
    # Clean the phone number
    clean_phone = re.sub(r'[^\d+]', '', phone_str)
    
    # Basic length check (minimum 8 digits for international numbers)
    if len(clean_phone) < 8:
        return False
    
    # Check if it contains mostly digits
    digit_count = sum(c.isdigit() for c in phone_str)
    if digit_count < 8:  # Minimum reasonable phone number length
        return False
    
    return True

def looks_like_phone_number(value):
    """
    Heuristic check if a value looks like a phone number
    """
    if not value or not isinstance(value, str):
        return False
    
    # Remove common separators and check
    clean_value = re.sub(r'[\s\-\(\)\+]', '', value)
    
    # Should be mostly digits
    if len(clean_value) < 8:
        return False
    
    digit_ratio = sum(c.isdigit() for c in clean_value) / len(clean_value)
    return digit_ratio > 0.7  # At least 70% digits\


def step3(request):
    """
    Step 3 – Content (initial + multi follow-up + multi smart questions)
    """
    wizard = _get_wizard_data(request)
    step3_data = wizard.get("step3", {})
    step2_data = wizard.get("step2", {})

    # VARIABLE LIST FROM CSV
    full_rows = step2_data.get("full_audience_data", []) or []
    variable_list = list(full_rows[0].keys()) if full_rows else []

    if request.method == "POST":

        # INITIAL MESSAGE
        initial_message = request.POST.get("initial_message", "").strip()

        # SMART QUESTIONS (first section)
        interested_list = request.POST.getlist("if_interested_msg[]")
        stop_list = request.POST.getlist("stop_msg[]")

        smart_questions = []
        for i in range(len(interested_list)):
            smart_questions.append({
                "if_interested": interested_list[i],
                "stop": stop_list[i]
            })

        # FOLLOW-UP SECTION
        follow_msgs = request.POST.getlist("followup_message[]")
        conditions = request.POST.getlist("condition[]")
        send_afters = request.POST.getlist("send_after[]")

        followups = []

        for idx in range(len(follow_msgs)):
            message = follow_msgs[idx].strip()

            # ❗ Skip blank follow-up rows
            if not message:
                continue

            condition = conditions[idx].strip() if idx < len(conditions) else ""
            send_after = send_afters[idx].strip() if idx < len(send_afters) else ""

            followups.append({
                "message": message,
                "condition": condition,
                "send_after": send_after,
                "smart_questions": []
            })

        # SAVE INTO WIZARD
        wizard["step3"] = {
            "initial_message": initial_message,
            "smart_questions": smart_questions,
            "followups": followups
        }

        _set_wizard_data(request, wizard)

        return redirect("campaign_step4")

    # GET SAVED VALUES FOR UI
    context = {
        "initial_message": step3_data.get("initial_message", ""),
        "smart_questions": step3_data.get("smart_questions", []),
        "followups": step3_data.get("followups", []),
        "variable_list": variable_list,
    }

    return render(request, "campaign_content.html", context)

def step4(request):
    """
    Step 4 – Schedule (start date/time, timezone, pacing).
    """
    wizard = _get_wizard_data(request)
    step3_data = wizard.get("step3", {})
    step4_data = wizard.get("step4", {})

    if request.method == "POST":
        # Check if it's an AJAX request for editing messages
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            initial_message = request.POST.get("initial_message", "").strip()
            followup_index = request.POST.get("followup_index")
            followup_message = request.POST.get("followup_message", "").strip()
            condition = request.POST.get("condition", "").strip()
            send_after = request.POST.get("send_after", "").strip()

            if initial_message:
                # Update initial message
                if "step3" not in wizard:
                    wizard["step3"] = {}
                wizard["step3"]["initial_message"] = initial_message
                _set_wizard_data(request, wizard)
                return JsonResponse({
                    "success": True,
                    "initial_message": initial_message
                })
            
            elif followup_index is not None and followup_message:
                # Update follow-up message
                if "step3" not in wizard:
                    wizard["step3"] = {}
                if "followups" not in wizard["step3"]:
                    wizard["step3"]["followups"] = []
                
                # Ensure we have enough follow-ups
                while len(wizard["step3"]["followups"]) <= int(followup_index):
                    wizard["step3"]["followups"].append({})
                
                wizard["step3"]["followups"][int(followup_index)] = {
                    "message": followup_message,
                    "condition": condition,
                    "send_after": send_after
                }
                _set_wizard_data(request, wizard)
                return JsonResponse({
                    "success": True,
                    "followup_message": followup_message,
                    "condition": condition,
                    "send_after": send_after
                })

        # Regular form submission for schedule data
        start_date = request.POST.get("start_date", "").strip()
        start_time = request.POST.get("start_time", "").strip()
        timezone_val = request.POST.get("timezone", "").strip()
        messages_per_day = request.POST.get("messages_per_day", "").strip()
        sending_between = request.POST.get("sending_between", "").strip()

        wizard["step4"] = {
            "start_date": start_date,
            "start_time": start_time,
            "timezone": timezone_val,
            "messages_per_day": messages_per_day,
            "sending_between": sending_between,
        }
        _set_wizard_data(request, wizard)

        return redirect("campaign_step5")

    context = {
        "start_date": step4_data.get("start_date", ""),
        "start_time": step4_data.get("start_time", ""),
        "timezone": step4_data.get("timezone", ""),
        "messages_per_day": step4_data.get("messages_per_day", ""),
        "sending_between": step4_data.get("sending_between", ""),
        "initial_message": step3_data.get("initial_message", "Hi {name}, I hope this message finds you well. We have an exciting opportunity that might interest you. Would you like to know more about our latest product launch?"),
        "followups": step3_data.get("followups", []),
    }
    return render(request, "campaign_schedule.html", context)

from django.http import JsonResponse

def step5(request):
    wizard = _get_wizard_data(request)

    step1 = wizard.get("step1", {})
    step2 = wizard.get("step2", {})
    step3 = wizard.get("step3", {})
    step4 = wizard.get("step4", {})

    phone_numbers = step2.get("phone_numbers", [])

    if request.method == "POST":
        missing = []

        # Validate
        if not step1.get("campaign_name"):
            missing.append("Campaign Name missing (Step 1)")

        if not step1.get("sender_number"):
            missing.append("Sender Number missing (Step 1)")

        phone_numbers = step2.get("phone_numbers", [])
        if not phone_numbers:
            missing.append("Audience not selected (Step 2)")

        if not step3.get("initial_message"):
            missing.append("Initial Message missing (Step 3)")

        followups = step3.get("followups", [])
        valid_followups = [f for f in followups if f.get("message", "").strip()]
        if not valid_followups:
            missing.append("At least one follow-up message is required (Step 3)")

        if missing:
            return JsonResponse({"success": False, "errors": missing})

        # Combine datetime (FOR SCHEDULING LATER ONLY - NOT STORING)
        try:
            start_date = step4.get("start_date")  # YYYY-MM-DD
            start_time = step4.get("start_time")  # HH:MM

            if start_date and start_time:
                scheduled_datetime = datetime.strptime(
                    f"{start_date} {start_time}",
                    "%Y-%m-%d %H:%M"
                )
            else:
                scheduled_datetime = None

        except Exception as e:
            print("Datetime error:", e)
            scheduled_datetime = None

        # Save Campaign
        try:
            campaign = Campaign.objects.create(
                campaign_name=step1.get("campaign_name"),
                description=step1.get("description", ""),
                sender_number=step1.get("sender_number"),
                message=step3.get("initial_message", ""),
                timezone=step4.get("timezone", ""),
                sending_window=step4.get("sending_between", ""),
                audience_source=step2.get("audience_source", ""),
                audience_count=len(phone_numbers),
            )

            # Save start date & time separately (your requirement)
            if step4.get("start_date"):
                campaign.start_date = step4.get("start_date")

            if step4.get("start_time"):
                campaign.start_time = step4.get("start_time")

            if step4.get("messages_per_day"):
                campaign.messages_per_day = step4.get("messages_per_day")

            campaign.save()

            # Save recipients
            for number in phone_numbers:
                Recipient.objects.create(
                    campaign=campaign,
                    phone_number=number,
                )

            # ⚡ SEND INITIAL MESSAGE NOW (ONLY FOR TESTING)
            initial_message = step3.get("initial_message", "Hello from your WhatsApp Campaign!")

            for number in phone_numbers:
                try:
                    send_whatsapp_message(number, initial_message)
                except Exception as e:
                    print("Send error:", e)

            # Clear wizard session
            request.session.pop(WIZARD_SESSION_KEY, None)

            return JsonResponse({"success": True})

        except Exception as e:
            return JsonResponse({
                "success": False,
                "errors": [f"Error saving campaign: {str(e)}"]
            })

    # GET render
    context = {
        "step1": step1,
        "step2": step2,
        "step3": step3,
        "step4": step4,
        "phone_numbers": phone_numbers, 
        "audience_count": len(phone_numbers),
    }

    return render(request, "campaign_review.html", context)


@require_POST
def update_step3_ajax(request):
    """
    AJAX endpoint to update step3 values inside the wizard session.
    Accepts:
      - kind=initial, initial_message
      - kind=followup, index, followup_message, condition, send_after
    """
    wizard = _get_wizard_data(request) or {}
    step3 = wizard.get("step3", {})
    kind = request.POST.get("kind")

    if kind == "initial":
            initial_message = request.POST.get("initial_message", "").strip()
            step3["initial_message"] = initial_message
            
            wizard["step3"] = step3
            _set_wizard_data(request, wizard)

            # 🎯 ADDED: Return the updated message for UI refresh
            return JsonResponse({"ok": True, "success": True, "initial_message": initial_message})

    elif kind == "followup":
            # ... (Your existing logic for index and followups)

            try:
                idx = int(request.POST.get("index", "0"))
            except ValueError:
                return JsonResponse({"ok": False, "error": "invalid index"}, status=400)

            followup_message = request.POST.get("followup_message", "").strip()
            condition = request.POST.get("condition", "").strip()
            send_after = request.POST.get("send_after", "").strip()

            followups = step3.get("followups", [])

            # Ensure list long enough
            while len(followups) <= idx:
                followups.append({
                    "message": "",
                    "condition": "",
                    "send_after": "",
                    "smart_questions": []
                })

            followups[idx]["message"] = followup_message
            followups[idx]["condition"] = condition
            followups[idx]["send_after"] = send_after

            step3["followups"] = followups

            wizard["step3"] = step3
            _set_wizard_data(request, wizard)

            # 🎯 ADDED: Return the updated message and meta data for UI refresh
            return JsonResponse({
                "ok": True, 
                "success": True, 
                "followup_message": followup_message,
                "condition": condition,
                "send_after": send_after,
                "index": idx,
            })

    else:
        return JsonResponse({"ok": False, "error": "invalid kind"}, status=400)

    wizard["step3"] = step3
    _set_wizard_data(request, wizard)

    return JsonResponse({"ok": True})

def create_folder(request):
    import json
    data = json.loads(request.body.decode("utf-8"))
    name = data.get("folder_name")

    folder = Folder.objects.create(name=name)

    return JsonResponse({
        "success": True,
        "folder": {"id": folder.id, "name": folder.name}
    })



def folder_list(request):
    folders = Folder.objects.all().order_by("-id")
    templates = Template.objects.filter(folder__isnull=True).order_by("-id")
    total_templates = templates.count()
    return render(request, "folder_list.html", {
        "folders": folders,
        "templates": templates,
        "total_templates": total_templates,
        "current_folder": None,
    })


def folder_view(request, folder_id):
    folder = Folder.objects.get(id=folder_id)
    templates = Template.objects.filter(folder=folder)

    return render(request, "folder_view.html", {
        "current_folder": folder,
        "templates": templates,
    })

def create_template(request):
    folder_id = request.GET.get("folder_id", None)

    if request.method == "POST":
        # 1. Standard POST data
        name = request.POST.get("name")
        body = request.POST.get("body")
        footer = request.POST.get("footer") # NOW YOU CAN SAVE FOOTER!
        category = request.POST.get("category")
        language = request.POST.get("language")
        folder_id_post = request.POST.get("folder_id")

        # Get header type from the *active* tab, e.g., 'Image' or 'None'
        # You need to pass the active type from the form, I'll assume a hidden field or default.
        # Since you don't have a hidden input for header_type, we'll determine it from the file uploads.
        header_type = 'None'
        header_file = None
        
        if request.FILES.get('header_image'):
            header_type = 'Image'
            header_file = request.FILES['header_image'] # You'll need to name your input fields
        elif request.FILES.get('header_video'):
            header_type = 'Video'
            header_file = request.FILES['header_video']
        elif request.FILES.get('header_document'):
            header_type = 'Document'
            header_file = request.FILES['header_document']


        # 2. Extract Smart Questions (Dynamic data)
        smart_questions = []
        # request.POST.getlist() returns a list of all values for a given key
        types = request.POST.getlist('smart_question_type[]')
        if_interested_msgs = request.POST.getlist('if_interested_msg[]')
        stop_msgs = request.POST.getlist('stop_msg[]')

        # Since you have separate fields for 'if_interested' and 'stop_messages'
        # we need to iterate over the length of the *block* which is implicit.
        # The structure is: [block1_type1, block1_type2, block2_type1, block2_type2, ...]
        # Based on your HTML: each block contains ONE 'if_interested' and ONE 'stop_messages'.
        
        for i in range(len(if_interested_msgs)):
            # The 'type' is redundantly stored in your HTML but we can map the index:
            # Type 1: if_interested (index 2*i)
            # Type 2: stop_messages (index 2*i + 1)
            
            # Smart Question 1: If Interested
            msg_if = if_interested_msgs[i].strip()
            if msg_if:
                 smart_questions.append({
                    'type': 'if_interested',
                    'message': msg_if
                 })
            
            # Smart Question 2: Stop Messages
            msg_stop = stop_msgs[i].strip()
            if msg_stop:
                smart_questions.append({
                    'type': 'stop_messages',
                    'message': msg_stop
                })

        # 3. Create Template object
        template = Template.objects.create(
            name=name,
            content=body,
            footer=footer, # Save footer
            category=category,
            language=language,
            folder_id=folder_id_post if folder_id_post else None,
            used_in_folder=True if folder_id_post else False,
            
            # Save files and header type
            header_type=header_type,
            header_file=header_file, 
            
            # Save Smart Questions as JSON
            smart_questions_data=smart_questions if smart_questions else None
        )

        # redirect back properly
        if folder_id_post:
            return redirect("folder_view", folder_id_post)
        else:
            return redirect("folder_list")

    return render(request, "create_template.html", {
        "folder_id": folder_id,
    })


def get_template_data(request, id):
    t = Template.objects.get(id=id)

    return JsonResponse({
        "name": t.name,
        "category": t.category,
        "language": t.language,

        # initial message
        "initial_message": t.content if t.content else "",

        # footer
        "footer": t.footer if t.footer else "",

        # header file / image video doc
        "header_type": t.header_type,
        "header_file": t.header_file.url if t.header_file else None,

        # smart questions JSON list
        "smart_questions": t.smart_questions_data if t.smart_questions_data else []
    })

def update_template(request, id):
    if request.method == "POST":
        data = json.loads(request.body)

        t = Template.objects.get(id=id)
        t.name = data["name"]
        t.category = data["category"]
        t.language = data["language"]
        t.content = data["content"]

        # Update smart questions
        t.smart_questions_data = [
            {"type": "custom", "message": msg}
            for msg in data["smart_questions"]
        ]

        t.save()

        return JsonResponse({"success": True})

    return JsonResponse({"success": False})


def delete_template(request, id):
    if request.method == "POST":
        Template.objects.filter(id=id).delete()
        return JsonResponse({"success": True})

    return JsonResponse({"success": False})


def groups_list(request):
    groups = Group.objects.all().order_by("title")
    return render(request, "groups_list.html", {"groups": groups})

def add_group(request):
    if request.method == "POST":
        Group.objects.create(
            title=request.POST["title"],
            description=request.POST.get("description")
        )
        return redirect("groups_list")

    return render(request, "add_group.html")

def edit_group(request, id):
    group = Group.objects.get(id=id)

    if request.method == "POST":
        group.title = request.POST["title"]
        group.description = request.POST.get("description")
        group.save()
        return redirect("groups_list")

    return render(request, "edit_group.html", {"group": group})

def delete_group(request, id):
    try:
        Group.objects.get(id=id).delete()
        return JsonResponse({"success": True})
    except:
        return JsonResponse({"success": False})
    
def add_contact(request):
    groups = Group.objects.all()

    if request.method == "POST":
        name = request.POST["name"]
        phone = request.POST["phone"]
        email = request.POST.get("email")

        group_id = request.POST.get("group")

        group_obj = None if group_id == "0" else Group.objects.get(id=group_id)

        Contact.objects.create(
            name=name,
            phone=phone,
            email=email,
            group=group_obj
        )

        return redirect("contacts_list")

    return render(request, "add_contact.html", {"groups": groups})


def contacts_list(request):
    group_id = request.GET.get("group")

    groups = Group.objects.all()

    if group_id:
        contacts = Contact.objects.filter(group_id=group_id)
        selected_group = Group.objects.get(id=group_id)
    else:
        contacts = Contact.objects.all()
        selected_group = None

    return render(request, "contacts_list.html", {
        "groups": groups,
        "contacts": contacts,
        "selected_group": selected_group,
    })

def import_contacts_csv(request):
    if request.method == "POST":

        title = request.POST.get("group_title")
        description = request.POST.get("group_description")
        file = request.FILES.get("csv_file")

        if not file:
            return JsonResponse({"success": False, "msg": "No file uploaded"})

        group = Group.objects.create(title=title, description=description)

        import csv, io
        data = file.read().decode("utf-8")
        reader = csv.DictReader(io.StringIO(data))

        for row in reader:
            Contact.objects.create(
                first_name=row.get("first_name"),
                last_name=row.get("last_name"),
                mobile_number=row.get("mobile_number"),
                language=row.get("language"),
                country=row.get("country"),
                email=row.get("email"),
                group=group
            )

        return JsonResponse({"success": True})

    return JsonResponse({"success": False})
