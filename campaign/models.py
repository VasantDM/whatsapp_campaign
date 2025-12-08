from django.db import models
from django.utils.timezone import now
from django.utils import timezone


# -----------------------------
# MAIN CAMPAIGN
# Stores data coming from all 5 steps of the wizard
# -----------------------------
# models.py
class Campaign(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('scheduled', 'Scheduled'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    # Step 1 – basic details
    campaign_name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    sender_number = models.CharField(max_length=20, blank=True)

    # Step 3 – content
    message = models.TextField()  # initial / primary message
    followup_message = models.TextField(blank=True)
    followup_condition = models.CharField(max_length=50, blank=True)
    followup_delay = models.CharField(max_length=50, blank=True)

    # Step 4 – schedule
    start_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    timezone = models.CharField(max_length=100, blank=True)
    messages_per_day = models.IntegerField(null=True, blank=True)
    sending_window = models.CharField(max_length=100, blank=True)

    # Audience meta (from step 2 / review)
    audience_source = models.CharField(max_length=50, blank=True)
    audience_count = models.IntegerField(null=True, blank=True)

    # ✅ ADD STATUS FIELD
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='draft'
    )

    # Media
    image = models.FileField(upload_to="campaign_images/", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)  # ✅ Add this too

    def __str__(self):
        return f"{self.campaign_name} ({self.status})"  # ✅ Show status in string

    class Meta:
        ordering = ['-created_at']  # ✅ Optional: order by newest first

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


 
class MessageReply(models.Model):
    wa_id = models.CharField(max_length=50)  # User WhatsApp number
    message_body = models.TextField()
    timestamp = models.DateTimeField(default=now)
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Reply from {self.wa_id}: {self.message_body[:30]}"


class CampaignFollowUp(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="followups")
    message = models.TextField()
    condition = models.CharField(max_length=255, blank=True, null=True)
    send_after = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Follow-up for {self.campaign.campaign_name}"

timezone.now

class Folder(models.Model):
    name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Template(models.Model):
    name = models.CharField(max_length=255)
    content = models.TextField(blank=True, null=True) # This is your 'body'

    category = models.CharField(max_length=255, blank=True, null=True)
    language = models.CharField(max_length=50, blank=True, null=True)

    folder = models.ForeignKey('Folder', on_delete=models.SET_NULL, null=True, blank=True)

    used_in_folder = models.BooleanField(default=False)

    # --- NEW FIELDS FOR HEADER & FOOTER ---
    # The 'footer' input from your form is not stored in the current model. Add it.
    footer = models.TextField(blank=True, null=True)

    # For File Uploads (Image, Video, Document)
    # FileField is best for this; it stores the file path in the DB.
    # Set upload_to to a desired directory within your MEDIA_ROOT.
    header_type = models.CharField(max_length=50, default='None') # e.g., 'Image', 'Video', 'None'
    header_file = models.FileField(upload_to='template_headers/', blank=True, null=True)

    # For Smart Questions (Multiple items with key/value pairs)
    # JSONField is the modern, best way to store complex, structured data in a single column.
    smart_questions_data = models.JSONField(default=list, blank=True, null=True)
    
    # ---------------------------------------

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
    

class Group(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Contact(models.Model):
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255, blank=True, null=True)
    mobile_number = models.CharField(max_length=20)
    language = models.CharField(max_length=50, blank=True, null=True)
    country = models.CharField(max_length=50, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    group = models.ForeignKey(
        Group, on_delete=models.SET_NULL,
        null=True, blank=True
    )

    def __str__(self):
        return f"{self.first_name} {self.last_name or ''}"
