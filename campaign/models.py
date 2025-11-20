from django.db import models
from django.utils.timezone import now


# -----------------------------
# MAIN CAMPAIGN
# Stores data coming from all 5 steps of the wizard
# -----------------------------
class Campaign(models.Model):
    # Step 1 – basic details
    campaign_name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    sender_number = models.CharField(max_length=20, blank=True)

    # Step 3 – content
    message = models.TextField()  # initial / primary message
    followup_message = models.TextField(blank=True)
    followup_condition = models.CharField(max_length=50, blank=True)
    followup_delay = models.CharField(max_length=50, blank=True)

    # Step 4 – schedule (stored for reference; actual delayed sending is out of scope here)
    start_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    timezone = models.CharField(max_length=100, blank=True)
    messages_per_day = models.IntegerField(null=True, blank=True)
    sending_window = models.CharField(max_length=100, blank=True)

    # Audience meta (from step 2 / review)
    audience_source = models.CharField(max_length=50, blank=True)
    audience_count = models.IntegerField(null=True, blank=True)

    # Media
    image = models.FileField(upload_to="campaign_images/", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.campaign_name


# -----------------------------
# PHONE NUMBERS & WAMID STORE
# -----------------------------
class Recipient(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=20)
    message_id = models.CharField(max_length=255, null=True, blank=True)  # WhatsApp message_id

    def __str__(self):
        return self.phone_number


# -----------------------------
# MESSAGE STATUS (sent, delivered, read, failed)
# -----------------------------
class MessageStatus(models.Model):
    message_id = models.CharField(max_length=255)
    recipient_id = models.CharField(max_length=50)
    status = models.CharField(max_length=50)
    timestamp = models.DateTimeField(default=now)
    error_code = models.CharField(max_length=50, null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.recipient_id} - {self.status}"


# -----------------------------
# REPLIES FROM USERS
# -----------------------------
class MessageReply(models.Model):
    wa_id = models.CharField(max_length=50)  # User WhatsApp number
    message_body = models.TextField()
    timestamp = models.DateTimeField(default=now)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Reply from {self.wa_id}: {self.message_body[:30]}"
