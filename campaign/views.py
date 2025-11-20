import csv
import io
import json
import requests
from datetime import datetime # Import datetime for use in step5
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.conf import settings

# Assuming your models are imported like this
from .models import Campaign, Recipient, MessageStatus, MessageReply 

WHATSAPP_URL = "EAAQ9qK0rtOYBPyTNa9pnhBKEathZCchFRhCp4ffaCAsBUHbQ8kUrNgYTlW2OZAbPSVgJF1oHOgzqFEpUe9BJhL7gdX5tAC7HoR9hjjZCe6vZBFDSe48nTLPR7PuBYsl08FYmZBH5ZBKbaGc9dOlio55cUt41VUt7HeVmUvozuyEuZAMlw64mX2q97tIHURZC0NGjc5nfBcxvHeS2hSRaGClIq69ngP0BkltCwwHc3bZBQ3JS1sgZDZD"
WHATSAPP_TOKEN = "846890768510988"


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

    response = requests.post(WHATSAPP_URL, json=payload, headers=headers)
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
    campaigns = Campaign.objects.all().order_by("-created_at")
    return render(request, "campaign_list.html", {"campaigns": campaigns})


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
    Normalizes into phone list and stores full structured rows in wizard session.
    """
    wizard = _get_wizard_data(request)
    step2_data = wizard.get("step2", {})

    if request.method == "POST":

        manual_numbers = request.POST.getlist("phone_number[]")
        csv_data_json = request.POST.get("csv_data_json", "").strip()

        phone_numbers = []
        full_audience_data = []
        audience_source = "manual"

        # Process manual numbers
        for num in manual_numbers:
            if not num:
                continue
            num = num.strip()
            if num:
                phone_numbers.append(num)
                full_audience_data.append({"phone_number": num})

        # If client-side JSON exists (preferred)
        if csv_data_json:
            audience_source = "csv"
            try:
                parsed = json.loads(csv_data_json)
                csv_rows = parsed.get("data", []) if isinstance(parsed, dict) else parsed

                # normalize keys and values for each row
                for raw_row in csv_rows:
                    cleaned = {}
                    for key, val in raw_row.items():
                        if key is None:
                            continue
                        k = str(key).strip()
                        v = "" if val is None else str(val).strip()
                        cleaned[k] = v

                    # try to find phone in common names
                    phone = (
                        cleaned.get('phone')
                        or cleaned.get('Phone')
                        or cleaned.get('number')
                        or cleaned.get('mobile')
                        or cleaned.get('phone_number')
                        or cleaned.get('contact')
                        or cleaned.get('msisdn')
                    )

                    # if phone found, keep it; otherwise still keep row (useful for variables)
                    if phone and phone.strip():
                        phone_numbers.append(phone.strip())
                    full_audience_data.append(cleaned)

            except (json.JSONDecodeError, TypeError) as e:
                # failed to parse JSON - leave lists as-is and log
                print("step2: failed to parse csv_data_json:", e)

        else:
            # Fallback: server-side file parse if file uploaded directly (in case JS didn't run)
            csv_file = request.FILES.get("csv_file")
            if csv_file:
                audience_source = "csv"
                try:
                    decoded = csv_file.read().decode('utf-8')
                    io_string = io.StringIO(decoded)
                    reader = csv.DictReader(io_string)
                    # print debug headers
                    print("Server CSV Columns =", reader.fieldnames)
                    for row in reader:
                        cleaned = {}
                        for key, val in row.items():
                            if key is None:
                                continue
                            k = str(key).strip()
                            v = "" if val is None else str(val).strip()
                            cleaned[k] = v

                        phone = (
                            cleaned.get('phone')
                            or cleaned.get('Phone')
                            or cleaned.get('number')
                            or cleaned.get('mobile')
                            or cleaned.get('phone_number')
                            or cleaned.get('contact')
                            or cleaned.get('msisdn')
                        )
                        if phone and phone.strip():
                            phone_numbers.append(phone.strip())
                        full_audience_data.append(cleaned)
                except Exception as e:
                    print("step2: server-side csv parse failed:", e)

        # Remove duplicates and normalize phone list
        unique_phone_numbers = list({p.strip() for p in phone_numbers if p and p.strip()})

        # Save to wizard and session (preserve your structure)
        wizard["step2"] = {
            "phone_numbers": unique_phone_numbers,
            "full_audience_data": full_audience_data,
            "audience_source": audience_source,
        }
        _set_wizard_data(request, wizard)

        # Debug print so you can see server log
        print("Step 2 Data Saved:", wizard["step2"])

        return redirect("campaign_step3")

    # GET path: render with any previously saved data
    context = {
        "phone_numbers": step2_data.get("phone_numbers", []),
        "audience_source": step2_data.get("audience_source", ""),
    }
    return render(request, "campaign_target_audience.html", context)


def step3(request):
    """
    Step 3 – Content (initial + multi follow-up + multi smart questions)
    """
    wizard = _get_wizard_data(request)
    step3_data = wizard.get("step3", {})
    step2_data = wizard.get("step2", {})

    # VAR LIST FROM CSV
    full_rows = step2_data.get("full_audience_data", []) or []
    variable_list = list(full_rows[0].keys()) if full_rows else []

    if request.method == "POST":

        # -------- INITIAL MESSAGE --------
        initial_message = request.POST.get("initial_message", "").strip()

        # -------- SMART QUESTIONS (first section) --------
        interested_list = request.POST.getlist("if_interested_msg[]")
        stop_list = request.POST.getlist("stop_msg[]")

        smart_questions = []
        for i in range(len(interested_list)):
            smart_questions.append({
                "if_interested": interested_list[i],
                "stop": stop_list[i]
            })

        # -------- FOLLOW-UP SECTIONS --------
        followups = []

        follow_msgs = request.POST.getlist("followup_message[]")
        conditions = request.POST.getlist("condition[]")
        send_afters = request.POST.getlist("send_after[]")

        # Example: follow_if_interested_msg[0] = ['hello','reply']
        # We must loop index wise
        follow_if_interested = request.POST.lists()  # capture all lists

        # Extract deep lists manually
        follow_if = []
        follow_stop = []

        # Django formats nested arrays as "follow_if_interested_msg[][]"
        for key, value in request.POST.lists():
            if key.startswith("follow_if_interested_msg"):
                follow_if.append(value)
            if key.startswith("follow_stop_msg"):
                follow_stop.append(value)

        # Build structured follow-ups
        for idx in range(len(follow_msgs)):
            followups.append({
                "message": follow_msgs[idx],
                "condition": conditions[idx],
                "send_after": send_afters[idx],
                "smart_questions": []
            })

            # attach smart questions for each follow-up
            if idx < len(follow_if):
                for q in range(len(follow_if[idx])):
                    followups[idx]["smart_questions"].append({
                        "if_interested": follow_if[idx][q],
                        "stop": follow_stop[idx][q] if idx < len(follow_stop) else ""
                    })

        # -------- SAVE INTO WIZARD --------
        wizard["step3"] = {
            "initial_message": initial_message,
            "smart_questions": smart_questions,
            "followups": followups
        }

        _set_wizard_data(request, wizard)

        return redirect("campaign_step4")

    # -------- GET SAVED VALUES FOR UI --------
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

def step5(request):
    """
    Step 5 – Review & launch.
    On POST we create the Campaign + Recipient rows using data from all steps.
    """
    wizard = _get_wizard_data(request)
    step1_data = wizard.get("step1", {})
    step2_data = wizard.get("step2", {})
    step3_data = wizard.get("step3", {})
    step4_data = wizard.get("step4", {})

    if request.method == "POST":
        # Use consistent local variable name 'campaign_name'
        campaign_name = step1_data.get("campaign_name") or "Untitled Campaign"
        description = step1_data.get("description", "")
        sender_number = step1_data.get("sender_number", "")

        initial_message = step3_data.get("initial_message", "")
        followup_message = step3_data.get("followup_message", "")
        condition = request.POST.get("condition", "").strip()
        send_after = request.POST.get("send_after", "").strip()

        start_date = step4_data.get("start_date") or None
        start_time = step4_data.get("start_time") or None
        timezone_val = step4_data.get("timezone", "")
        messages_per_day = step4_data.get("messages_per_day") or None
        sending_between = step4_data.get("sending_between", "")

        phone_numbers = step2_data.get("phone_numbers", [])
        audience_source = step2_data.get("audience_source", "")

        audience_count = len(phone_numbers)

        # Create Campaign
        campaign = Campaign.objects.create(
            campaign_name=campaign_name, # <--- CORRECTED ARGUMENT NAME
            description=description,
            sender_number=sender_number,
            message=initial_message,
            followup_message=followup_message,
            followup_condition=condition,
            followup_delay=send_after,
            timezone=timezone_val,
            sending_window=sending_between,
            audience_source=audience_source,
            audience_count=audience_count or None,
        )

        # Parse and attach schedule fields if provided
        # from datetime import datetime (already imported at the top)

        if start_date:
            try:
                campaign.start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            except ValueError:
                pass

        if start_time:
            try:
                campaign.start_time = datetime.strptime(start_time, "%H:%M").time()
            except ValueError:
                pass

        if messages_per_day:
            try:
                campaign.messages_per_day = int(messages_per_day)
            except (TypeError, ValueError):
                pass

        campaign.save()

        # Create Recipient rows (no automatic sending here – just storing audience)
        for number in phone_numbers:
            Recipient.objects.create(
                campaign=campaign,
                phone_number=number,
            )

        # Clear wizard from session
        if WIZARD_SESSION_KEY in request.session:
            del request.session[WIZARD_SESSION_KEY]

        return redirect("campaign_list")

    context = {
        "step1": step1_data,
        "step2": step2_data,
        "initial_message": step3_data.get("initial_message", ""),
        "followups": step3_data.get("followups", []),
        "smart_questions": step3_data.get("smart_questions", []),
        "step3": step3_data,
        "step4": step4_data,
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

    elif kind == "followup":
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

    else:
        return JsonResponse({"ok": False, "error": "invalid kind"}, status=400)

    wizard["step3"] = step3
    _set_wizard_data(request, wizard)

    return JsonResponse({"ok": True})