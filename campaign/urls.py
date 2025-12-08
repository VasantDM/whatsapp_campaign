from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # path("create_campaign/", views.create_campaign, name="create_campaign"),
    # path('campaign/target-audience/', views.campaign_target_audience, name='campaign_target_audience'),
    path('', views.dashboard, name='dashboard'),
    path("campaigns/", views.campaign_list, name="campaign_list"),
    path("replies/", views.view_replies, name="view_replies"),
    path("webhook/", views.whatsapp_webhook, name="whatsapp_webhook"),


    path('create_campaign/', views.step1, name='campaign_step1'),
    path('campaign/step-2/', views.step2, name='campaign_step2'),
    path('campaign/step-3/', views.step3, name='campaign_step3'),
    path('campaign/step-4/', views.step4, name='campaign_step4'),
    path('campaign/step-5/', views.step5, name='campaign_step5'),

    path('campaign/update-step3-ajax/', views.update_step3_ajax, name='update_step3_ajax'),
    path("folders/", views.folder_list, name="folder_list"),
    path("templates/", views.folder_list, name="folder_list"),
    path("templates/folder/<int:folder_id>/", views.folder_view, name="folder_view"),
    path("templates/create/", views.create_template, name="create_template"),
    path("templates/create-folder/", views.create_folder, name="create_folder"),
    path("templates/get/<int:id>/", views.get_template_data),
    path("templates/update/<int:id>/", views.update_template, name="update_template"),
    path("templates/delete/<int:id>/", views.delete_template, name="delete_template"),

    path("contacts/", views.contacts_list, name="contacts_list"),
    path("contacts/import-csv/", views.import_contacts_csv, name="import_contacts_csv"),
    path("contacts/add/", views.add_contact, name="add_contact"),
]
