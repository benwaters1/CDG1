"""Run the whole test suite.

    python tests/run.py            all suites
    python tests/run.py routes     just the ones whose name contains "routes"

Nothing to install: no pytest, no fixtures, no database of its own to set up.
The suite copies the current database to a throwaway file and runs against
that, so it never touches real staff or guest records and leaves nothing
behind. Exits non-zero if anything failed, so CI can use it as-is.
"""
import os
import glob
import sys
import traceback

import _harness  # noqa: F401  — sets GUDANES_DB_PATH before app is imported

SUITES = [
    "test_auth",
    "test_routes",
    "test_staff_today",
    "test_owner_home",
    "test_chat",
    "test_assistant",
    "test_guest_import",
    "test_rg_waitlist_import",
    "test_booked_to_come_letter",
    "test_campaign_news_address",
    "test_way_back_in",
    "test_access_levels",
    "test_user_management",
    "test_booking_quote",
    "test_booking_bill",
    "test_booking_lifecycle",
    "test_booking_payment",
    "test_guest_portal",
    "test_house_capacity",
    "test_availability_calendar",
    "test_workshop_money",
    "test_part_payments",
    "test_autocharge",
    "test_payments_counted_once",
    "test_balances_to_collect",
    "test_moved_from_retreatguru",
    "test_retreatguru_import",
    "test_rg_second_run",
    "test_workshop_register",
    "test_workshop_guest_details",
    "test_lists_open_on_now",
    "test_owed_everywhere",
    "test_customer_record",
    "test_events_list",
    "test_deposit_and_dates",
    "test_refund_desk",
    "test_refund_followups",
    "test_guest_account_statement",
    "test_contact_history",
    "test_who_changed_a_booking",
    "test_consent_and_profile_history",
    "test_links_and_the_record",
    "test_tags_and_the_guest_list",
    "test_everything_we_hold",
    "test_stop_using_my_details",
    "test_statements_line_by_line",
    "test_receipts_carry_statements",
    "test_every_transaction",
    "test_mail_log",
    "test_changes_log",
    "test_website_analytics",
    "test_booking_attribution",
    "test_workshop_rooms",
    "test_workshop_included",
    "test_workshop_photo",
    "test_workshop_lifecycle",
    "test_workshop_minimum",
    "test_workshop_sheet",
    "test_workshop_materials",
    "test_workshop_alumni",
    "test_workshop_rooming",
    "test_session_capacity",
    "test_solo_occupancy",
    "test_workflows",
    "test_operations",
    "test_areas",
    "test_arrivals_sheet",
    "test_early_checkin",
    "test_occasion_prep",
    "test_approvals_money",
    "test_closing_loops",
    "test_list_view",
    "test_crawlers_and_proof",
    "test_consequences",
    "test_pos",
    "test_service_day",
    "test_after_midnight",
    "test_moment_readers",
    "test_pos_journal",
    "test_on_the_house",
    "test_pos_archive",
    "test_menu_day",
    "test_dinner_covers",
    "test_card_capacity",
    "test_dietary_clashes",
    "test_menu_read",
    "test_formule",
    "test_beverage_pours",
    "test_packages",
    "test_package_price",
    "test_insurance",
    "test_vault",
    "test_vault_key_change",
    "test_contract_deadlines",
    "test_performance_reviews",
    "test_offboarding",
    "test_account_access",
    "test_hr_notes",
    "test_profile_privacy",
    "test_onboarding_kit",
    "test_payroll_blockers",
    "test_pos_floor",
    "test_leave_accrual",
    "test_vat_working",
    "test_vat_not_registered",
    "test_ical_sync",
    "test_waitlist",
    "test_room_waitlist_signup",
    "test_stock_ledger",
    "test_shopping_basket",
    "test_waitlist_other",
    "test_house_crud",
    "test_hr_compliance",
    "test_animals",
    "test_confirmed_facts",
    # The same payment rules, held to the letters as STORED (14 October 2026).
    "test_stored_letter_drift",
    "test_settings_readable",
    "test_pages_never_answered",
    "test_pages_behind_providers",
    "test_event_run_sheet",
    "test_card_and_rate",
    "test_seven_gaps",
    "test_photo_mirror",
    "test_booking_bar",
    "test_booking_journey",
    "test_the_whole_way_through",
    "test_funnel_forms",
    "test_pass",
    "test_site_audit",
    "test_caption_suggestions",
    "test_social_connect",
    "test_meta_token",
    "test_social_publishing",
    "test_camera_ingest",
    "test_receipt_scanner",
    "test_receipts_from_a_phone",
    "test_receipt_reading_checks",
    "test_invoices_from_inboxes",
    "test_receipts_microsoft_check",
    "test_receipt_photo_check",
    "test_receipt_live_camera",
    "test_receipt_bank_names",
    "test_receipt_photo_batch",
    "test_receipt_pieces_and_copies",
    "test_accounts_inbox_folders",
    "test_retreat_spending",
    "test_receipt_company_register",
    "test_invoices_to_pay",
    "test_supplier_accounts_learned",
    "test_receipt_categories",
    "test_receipts_missing_by_shop",
    "test_receipt_true_copies",
    "test_reference_prefixes",
    "test_workshop_calendar",
    "test_photo_intake",
    "test_photo_tray",
    "test_photo_sizes",
    "test_house_day",
    "test_house_operations",
    "test_house_reports",
    "test_house_ledger",
    "test_management_reports",
    "test_campaign_email",
    "test_campaign_queue",
    "test_workshop_announce",
    "test_email_outbox",
    "test_email_provider",
    "test_rates_and_replies",
    "test_email_templates",
    "test_template_editor",
    "test_booking_com_mail",
    "test_booking_com_stays",
    "test_door_lock",
    "test_house_guide",
    "test_deploy_behind_main",
    "test_room_lineup",
    "test_dining_switch",
    "test_newsletter",
    "test_gallery",
    "test_site_images",
    "test_site_photo_swap",
    "test_exports",
    "test_destructive",
    "test_money_ahead",
    "test_maintenance",
    "test_site_plans",
    "test_backup_alert",
    # 16 Dec 2026: the recovery guide, from the server every Monday.
    "test_recovery_guide",
    "test_payments",
    "test_stripe_webhook",
    "test_stripe_price_drift",
    "test_promo_privacy",
    "test_promo_blast",
    "test_group_mail",
    # 25 Nov 2026: Send Bulk Email in the menu, and written with fonts and sizes.
    "test_bulk_email_formatting",
    "test_group_letter_schedule",
    "test_letters_named",
    "test_delivery_reports",
    "test_terminal",
    "test_reader_charge_once",
    "test_reader_while_settled",
    "test_reader_webhook",
    "test_arrive",
    "test_timesheet_repair",
    "test_staff_lifecycle",
    "test_hr_records",
    "test_vehicles",
    "test_transfers_asked",
    "test_names_for_people",
    "test_close_rooms",
    "test_team_figures",
    "test_team_pages",
    "test_offline",
    "test_translations",
    "test_page_translation",
    "test_translation_guest_words",
    "test_one_word_labels",
    "test_claude_answers",
    "test_claude_schema_limits",
    "test_staff_language",
    "test_whats_on",
    "test_whats_on_through_the_year",
    "test_whats_on_kept_up",
    "test_stay_occasions",
    "test_occasion_map_photo",
    "test_dinner_at_gudanes",
    "test_dinner_menu_builder",
    "test_dinner_guest_paths",
    "test_dinner_costing",
    "test_dinner_till",
    "test_dinner_menu_render",
    "test_dinner_followups",
    "test_retreat_celebrations",
    "test_getting_here",
    "test_ateliers",
    "test_atelier_recap",
    "test_navigation",
    "test_nav_reachable",
    "test_front_page",
    "test_confirmations",
    "test_social_schedule",
    "test_design",
    "test_table_overflow",
    "test_room_calendar_on_a_phone",
    "test_row_headings",
    "test_input_fields",
    "test_entities_as_text",
    "test_form_layout",
    "test_links",
    "test_error_pages",
    "test_seo_files",
    "test_rota_clashes",
    "test_cover_gaps",
    "test_rota_vs_clock",
    "test_hr_management_links",
    "test_skills",
    "test_overtime",
    "test_repeat_guests",
    "test_room_economics",
    "test_still_out",
    "test_roll_call",
    "test_what_a_night_earns",
    "test_hours_and_tips",
    "test_road_notice",
    "test_salvage_handover",
    "test_sick_note",
    "test_insurer_notice",
    "test_home_warnings",
    "test_home_warning_clear",
    "test_waitlist_offer",
    "test_watch_tasks",
    "test_job_outcomes",
    "test_automation_switches",
    "test_public_writes",
    "test_connection_hygiene",
    "test_security_headers",
    "test_money_routes",
    "test_wages",
    "test_labour_honesty",
    "test_outlook",
    "test_booking_email",
    "test_booking_form_errors",
    "test_abandoned_checkout",
    "test_checkout_starts",
    "test_room_deposits",
    "test_deposit_categories",
    "test_vouchers",
    "test_event_promo",
    "test_city_tax_arrears",
    "test_kitchen_sheet",
    "test_pennylane_split",
    "test_revenue_categories",
    "test_extras_due",
    "test_extras_board",
    "test_guest_list_history",
    "test_workshop_session_page",
    "test_events_pipeline",
    "test_every_country",
    "test_who_fits",
    "test_reserve_a_room",
    "test_another_room",
    "test_party_rooms",
    "test_desk_party",
    "test_one_definition",
    "test_add_a_booking",
    "test_workshops_needs",
    "test_restaurant_desk",
    "test_front_desk",
    "test_every_stay_has_a_profile",
    "test_channel_checkin",
    "test_direct_checkin",
    "test_desk_checkin",
    "test_extras_at_booking",
    "test_chateau_tour",
    "test_no_control_characters",
    "test_extra_vat",
    "test_ics_feeds",
    "test_workshop_nights_and_channels",
    "test_shift_actions",
    "test_guest_account",
    "test_bulk_confirm",
    "test_bulk_honesty",
    "test_bulk_tasks",
    "test_task_admin",
    "test_payment_landing",
    "test_room_order",
    "test_guest_amendments",
    "test_dinner_dietary_notice",
    "test_health_notes_in_copies",
    "test_room_balance_reminder",
    "test_extras_offer_letter",
    "test_my_hours",
    "test_pay_reviews",
    "test_money_reports",
    "test_budget",
    "test_capital_spend",
    "test_night_cost",
    "test_filling_gaps",
    "test_filings",
    "test_discount_outcomes",
    "test_noindex_meta",
    "test_language_addresses",
    "test_retreat_addresses",
    "test_structured_data",
    "test_privacy",
    "test_terms",
    "test_refunds",
    "test_money_out",
    "test_finance_functions",
    "test_outbox_lock",
    "test_form_prefill",
    "test_company_records",
    "test_companies",
    "test_legal_notice",
    "test_estate",
    "test_pennylane_send",
    "test_pricing",
    "test_promo_and_ledger",
    "test_public_forms",
    "test_phone_numbers",
    "test_reset_code",
    "test_texting",
    "test_checkin_texts",
    "test_guest_text_wording",
    "test_room_feedback",
    "test_digest_and_hub",
    "test_guest_self_service",
    "test_private_urls",
    "test_private_stays",
    "test_optout_and_flags",
    "test_till_and_toggles",
    "test_till_merge_money",
    "test_expense_files",
    "test_guest_bill_loop",
    "test_outstanding",
    "test_auto_receipt",
    "test_part_payment",
    "test_walk_in",
    "test_owner_writes",
    "test_shell_cache",
    "test_city_tax",
    "test_city_tax_charged",
    "test_event_money",
    "test_event_terms",
    "test_no_email_guest",
    "test_pennylane_revenue",
    "test_booking_race",
    "test_restore_drill",
    "test_backup_resilience",
    # The nightly copy to OneDrive: the database and every file, thirty days.
    "test_backup_onedrive",
    "test_comms_and_escalation",
    "test_house_config",
    "test_accessibility",
    "test_supplier_invoices",
    "test_staff_claims",
    "test_reviews",
    "test_vehicle_papers",
    "test_cover_register",
    "test_police_register",
    "test_dead_context",
    "test_dead_keys",
    "test_extras_cancel",
    "test_newsletter_reach",
    "test_data_requests",
    "test_room_board",
    "test_breakages",
    "test_house_upkeep",
    "test_restaurant_four",
    "test_restaurant_instant",
    "test_dining_days",
    "test_buying",
    "test_kitchen",
    "test_kitchen_wall",
    "test_access",
    "test_rota_templates",
    "test_agreements",
    "test_publish_consent",
    "test_room_checks",
    "test_no_show_rooms",
    "test_what_a_stay_owes",
    "test_orphan_templates",
    "test_guest_page",
    "test_stay_cost",
    "test_next_free",
    "test_share_link",
    "test_travelling_together",
    "test_weather",
    "test_weather_jobs",
    "test_book_weather",
    "test_own_record",
    "test_utc_slices",
    "test_stamp_times",
    "test_read_write_parity",
    "test_acting_upwards",
    "test_no_overbooking",
    "test_add_room",
    "test_cancel_and_reject",
    "test_declines",
    "test_estate_actions",
    "test_api_tokens",
    "test_ical_routes",
    "test_owner_edits",
    "test_provider_off",
    "test_stale_mail",
    "test_awaiting_answer",
    "test_refused_cards",
    "test_voids",
    "test_old_addresses",
    "test_staff_address",
    "test_addin_address",
    "test_reports_index",
    "test_reopened_bills",
    "test_guest_keys_and_photos",
    "test_recorded_never_read",
    "test_receipt_sequence",
    "test_unasked_questions",
    "test_delivered_and_deposit",
    "test_house_facts_on_pages",
    "test_final_numbers_moved",
    "test_one_off_search_boxes",
    "test_who_decided",
    "test_rate_limit_retention",
    "test_nightly_machinery",
    "test_restart_safe_jobs",
    "test_nightly_jobs",
    "test_who_did_it",
    "test_stated_windows",
    "test_availability_picture",
    "test_empty_form_crashes",
    "test_rendered_markup",
    "test_outbox_retention",
    "test_orphan_pages",
    "test_palette_search",
    "test_static_stamp",
    "test_next_up",
    "test_availability_wording",
    "test_room_edit_keeps",
    "test_stay_list_price",
    "test_stripe_labels",
    "test_corrections_2026_10_16",
    "test_room_names_2026_10_16",
    "test_paid_letter_balance",
    "test_family_suite_beds",
    "test_contact_enquiry_spam",
    "test_contact_enquiry_letter",
    "test_public_forms_required",
    "test_enquiries_on_home",
    "test_contact_form_guard",
    "test_workshops_fifteen",
    "test_google_setup_z30",
    "test_contact_topic_z29",
    "test_card_copy_2026_10_22",
    "test_price_a_night",
    "test_languages_page",
    "test_share_images",
    "test_stripe_webhook_tool",
    "test_readiness_on_home",
    "test_owner_figures",
    "test_meetings",
    "test_restoration_record",
    "test_camera_roll",
    "test_channel_stays_page",
    "test_deletes",
    "test_payment_returns",
    "test_guests_and_staff",
    "test_template_shadowing",
    "test_empty_nights",
    "test_room_calendar_agrees",
    "test_booking_parties",
    "test_guest_record",
    "test_guest_preferences_apply",
    "test_party_bill",
    "test_split_bill",
    "test_till_vat_rows",
    "test_correspondence",
    "test_second_contact",
    "test_record_history",
    "test_clock_change",
    "test_one_search_box",
    "test_offline_actions",
    "test_html_email",
    "test_letters_drawn",
    "test_letter_design",
    "test_letter_house_style",
    "test_mail_redirect",
    "test_not_live_yet",
    "test_guest_emails",
    "test_refund_cancel_steps",
    "test_cancelled_owes_nothing",
    "test_bill_and_payment_words",
    "test_chef_program",
    "test_where_the_gates_are",
    "test_columns_that_exist",
    "test_review_invitation",
    "test_itinerary",
    "test_price_agreed",
    "test_stay_restamp",
    "test_payment_ledger",
    "test_event_agreement",
    "test_public_calendar",
    "test_nights_struck_out",
    "test_event_day",
    "test_event_worth",
    "test_pay_statement",
    "test_calling_it_off",
    "test_called_off_frees_the_house",
    "test_called_off_is_not_on",
    "test_guest_record_fields",
    "test_guest_management",
    "test_merge_tags",
    "test_pace",
    "test_booking_source",
    "test_saved_views",
    "test_bookings_list",
    "test_booking_page",
    # 24 Nov 2026: the room booking path, search to Pay & book (BRIEF-booking-flow-24-nov).
    "test_booking_flow_24_nov",
    # 24 Nov 2026: the room page a guest books from -- the form first, and Pay & book in sight, every state.
    "test_book_form_first",
    "test_unreachable_code",
    "test_handover_check",
    "test_repair_handover",
    "test_room_channel_name",
    "test_room_facts",
    "test_job_hour_windows",
    "test_whatsapp_channel",
    "test_till_touch_targets",
    "test_staff_header_on_a_phone",
    "test_back_in_the_app",
    "test_stays_on_a_phone",
    "test_nothing_overprints",
    "test_owner_pages_read_cleanly",
    "test_text_stands_clear",
    "test_one_list_of_tables",
    "test_automation_page",
    "test_held_email_list",
    "test_chips_not_dropdowns",
    "test_cards_fold_their_forms",
    "test_one_money_spelling",
    "test_one_window_control",
    "test_menu_groups",
    "test_menu_layout",
    "test_settings_hub",
    # The Outlook add-in and the house calendar, 13 October 2026.
    "test_guest_dossier",
    "test_addin_sign_in",
    "test_email_history",
    "test_reply_drafting",
    "test_outlook_addin",
    "test_send_check",
    "test_send_check_french_reply",
    "test_addin_signature",
    # Shared inboxes and a pinned Guest pane, 19 October 2026.
    "test_addin_shared_inboxes",
    # 22 October 2026: a new add-in version reaches the owner as a task.
    "test_addin_version",
    "test_house_calendar",
    "test_house_calendar_default",
    "test_calendar_cards",
    # Dates for the house -- the school holidays -- 17 October 2026.
    "test_house_dates",
    # Brief of 15 October 2026.
    "test_tech_email",
    # Brief of 19 October 2026: the summary to website@, a statement read once.
    "test_summary_to_website",
    "test_statement_reads_once",
    "test_staff_accounts",
    "test_check_in_times",
    # Ateliers and stays on every day they cover, 15 October 2026.
    "test_calendar_every_day",
    # The owner, 19 October 2026: the calendar hard to read and to add to,
    # the charcuterie reminder on a Sunday, the event and workshop manager.
    "test_extras_days_off",
    "test_event_page",
    "test_workshop_programme_page",
    "test_calendar_drawn",
    # The winter rest read from the rooms' own closures, z27 item 17.
    "test_winter_rest",
    # Booking.com's subject-only booking email, paired with the room's
    # calendar; every Booking.com block drawn; one atelier chip a day
    # (handover z27, 17 October 2026).
    "test_booking_com_subject_stays",
    # One Booking.com reservation for several rooms -- Chiodi, 6348479172,
    # the King Suite and the Twin Room (Ground Floor) (9 November 2026).
    "test_booking_com_multi_room",
    "test_booking_com_watch",
    "test_booking_com_statement",
    "test_booking_com_in_returns",
    # An occasion's prices, entered on Booking.com by hand: the list, the
    # task, and what changes after a line is entered (25 November 2026).
    "test_booking_com_prices",
    "test_kitchen_logs",
    "test_pool_book",
    "test_city_tax_year",
    # Five rooms let a night, never six: the sixth room, z28 item 1.
    "test_rooms_let_a_night",
    # Brief of 17 October 2026: forms that post without a token, and the
    # house's own inboxes in the mail log and the delivery reports.
    "test_form_csrf_tokens",
    "test_house_inbox_delivery",
    "test_workshop_deposit_hold",
    "test_workshop_started_again",
    "test_form_bot_guard",
    "test_bot_registrations_listed",
    "test_newsletter_signup",
    # 22 October 2026: script sign-ups from before the guards, already on the list.
    "test_newsletter_script_signups",
    "test_newsletter_squarespace_import",
    "test_route_map",
    # 19 October 2026: the phone's home screen the owner expected and never got.
    "test_phone_home",
    # 22 October 2026, the staff side read on a busy day: a task opens what it
    # is about and a room's checklist reads as one; dates, labels and search
    # hits in the house's words; the button you came for, within reach.
    "test_tasks_open_what_they_are_about",
    "test_a_busy_day_in_words",
    "test_buttons_within_reach_on_a_phone",
    # 26 October 2026: the owner's retreats copy deck, its photographs and old pages.
    "test_retreats_deck",
    # 27 October 2026, the image layout brief: the twelve picture components and
    # /design, and every public page keeping its words while the photographs move.
    "test_picture_components",
    "test_copy_unchanged",
    # 28 October 2026: the retreat pages converted, one photograph a day.
    "test_retreat_pictures",
    "test_home_pictures",
    # 9 November 2026: the rest of the public pages, brief sections 4.3 to 4.7.
    "test_page_pictures",
    # 9 November 2026, evening: the owner's second review of the site -- the pages a third
    # of their length, one newsletter form, the words and the photographs.
    "test_site_review_2",
    "test_public_pages_measured",
    # 25 Nov 2026 (owner's screenshots): a tall photograph opened at the left of the screen, and a
    # workshop guest's signature ran out through its card's frame. Measured in a browser.
    "test_lightbox_and_signatures",
    # 23 Nov 2026: a drawing beside every place on /whats-on, put in at the response (owner: "all the plain text is not good").
    "test_nearby_art",
    "test_cuisine_terroir",
    # 9 November 2026: the photograph at the top of a page at the size it is shown.
    "test_hero_sizes",
    # 9 November 2026: each room's own words on its page, and its bathroom on the ground floor.
    "test_room_words",
    "test_room_features",
    # 10 November 2026: a night is a bed and breakfast, the retreats have the gourmet chefs.
    "test_bnb_comparisons",
    # 10 November 2026: a room marked ready in one tap from the Today page.
    "test_room_mark_ready",
    # 12 November 2026: the waitlist note says how many, and why each room said no.
    "test_waitlist_email",
    # 23 November 2026 (site audit): the heroes -- the event pages' navy art and its button, /history's postcard
    # and dates, and the currency control over a photograph.
    "test_heroes_audited",
    # 23 November 2026: the come-back letters (a year on, before an anniversary) and the review
    # invitation readied (owner: "yes to 2 just ready the email first", "4 yes we will do that").
    "test_come_back_letters",
    # 23 November 2026 (owner): an atelier on the dates a guest searched is offered, on /book, a room's page
    # and its live quote, not only given as the reason every room says no.
    "test_atelier_on_your_dates",
    "test_toulouse_meeting",
    "test_any_reference",
    "test_workshop_four",
    # 23 November 2026: /events/photoshoots opens on a shoot, says how a shoot works, and its enquiry
    # arrives with Photography or film chosen.
    "test_photoshoots",
    "test_guest_letters",
    "test_weddings_top",
    "test_private_top",
    # 24 Nov 2026: the private page is a private retreat; JBL (BRIEF-private-retreat-and-images, 1 and 2).
    "test_private_retreat",
    "test_split_heights",
    "test_navy_bands",
    "test_drawn_as_meant",
    "test_hero_words_read",
    "test_buttons_and_summaries",
    # 25 Nov 2026: the RetreatGuru private stay, brought in and holding the château (the same brief, 1b).
    "test_private_stay_held",
    # 12 Dec 2026 (owner: "get rid of the marketing page... it's meant to be a registration link"): a private
    # stay's link opens its form, a list of dates or a page saying none is open; and no cats on the site.
    "test_private_link_registers",
    # 23 November 2026: the photographs the owner will not have on the site, by what they show.
    "test_photos_refused",
    # 9 November 2026: the address opens the map and sits under the home page's
    # hero, and every public page measured for its margins at three widths.
    "test_house_address",
    "test_public_margins",
    # 9 November 2026: every retreat's days rewritten broader, headed "Day 1 ·
    # Friday · Vendredi" from its dates, and made to make sense on those days.
    "test_retreat_days",
    # Brief of 10 November 2026, the Microsoft 365 pieces: Inbox Flags that can
    # be empty, an email about its own booking, and a calendar event Microsoft
    # refused 64,668 times.
    "test_inbox_flags_quiet",
    "test_email_own_booking",
    "test_house_calendar_refused",
    # 11 November 2026: a tick in a task subject stopped the calendar pass
    # on a cp1252 console. Every log line goes through log_line, which never
    # raises, and app.py holds no print().
    "test_log_line",
    # 23 November 2026, the owner's website brief: /press rebuilt, the old
    # press archive redirected, the rooms' French titles, and /links.
    "test_website_brief_2026_11_23",
    # 24 November 2026, the owner's brief for /restoration: the painted beams
    # and the frescoes in a section of their own, and the timeline to 2026.
    "test_restoration_page",
    # 24 November 2026: the old addresses to The History, the crest as the
    # site's icon, and a sharp photograph at the top of /press.
    "test_history_redirects_and_icon",
    # 24 November 2026, the same brief, sections 6 to 11: weddings seat eighty inside and are all
    # inclusive, the wedding quote, the event pages most important first, /facilities beside the
    # grounds with cycling, and every description of a retreat ending open.
    "test_wedding_inclusive",
    "test_facilities_domaine",
    "test_retreats_end_open",
    # 23 November 2026, the owner's retreats brief: /workshops leads with what
    # a guest does, the bathrooms honestly, and what is included before the price.
    "test_retreats_page_sells",
    # 24 November 2026, the owner's full review of the public site: the old words, the rooms' labels,
    # /story said once, /restaurant as The Table, rows that line up, photographs first, phone tap targets.
    "test_site_review_24_nov",
    # 26 November 2026, the owner's second sweep: the restaurant page off the site, Bruce alone, the
    # hero's third line, the naming rule (retreats, the full château experience), the brocante tour.
    "test_sweep_26_nov",
    "test_home_26_nov",
    # 26 November 2026 (owner, of the home page on an iPhone: "this doesnt look very good"): on a phone the
    # photograph is a band across the top and the words sit on the navy below it, not on the château's stone.
    "test_home_hero_phone",
    # 26 November 2026 (owner: "I don't like the homepage on the mobile"): fifteen screens to six and a little,
    # the one choice asked once, the rooms and the quotes to swipe, every photograph's copy twice its drawn width.
    "test_home_on_a_phone",
    # 28 November 2026 (owner, of the estate from the air opening the rooms: "this photo is all fuzzy"): a
    # photograph cropped to fill a taller box is fetched for the width it is drawn at, not its box's.
    "test_cover_photo_sizes",
    # 29 November 2026 (owner, of the home page: "hard to see these drop downs"): the header's white over a
    # photograph reached the dropdown panel's links, white on cream; navy now, whatever the header is doing.
    "test_subnav_legible",
    # 27 November 2026 (owner: yes to a shorter footer on a phone): Visit and Help each a button over its list
    # below 600px, the newsletter on one row, the drawing smaller; 1,955px to about 1,224 on every page.
    "test_footer_on_a_phone",
    # 26 November 2026 (owner): the claw-foot bath off the Twin, the King Room and the ground-floor Twin.
    "test_room_page_bath",
    # 26 November 2026 (owner): five guest rooms said, the room with the plates on the wall, the wallpaper pair.
    "test_owner_notes_26_nov",
    # 26 November 2026, Microsoft 365 on the owner home: a reply kept in any inbox's Sent Items answers
    # an email in any other; who wrote each flag, guests first.
    "test_inbox_replies_everywhere",
    # A draft left in a house mailbox's own Drafts, never sent (9 Dec 2026).
    "test_mailbox_drafts",
    # And files on it -- a menu, a brochure, an invoice -- all or none (11 Dec 2026).
    "test_mailbox_drafts_attachments",
    # 27 November 2026 (owner: "I don't want all the emails on there" -- "just a notification of guest
    # replies"): the inbox panel off the owner home, and one notification an email from a guest the app knows.
    "test_guest_reply_notice",
    # And the owner's own Outlook diary among the house's day, time and subject only.
    "test_owner_diary_on_the_day",
    # 27 November 2026, the back-end review: the pages staff open first, on a day with people in it
    # -- Home's clock button and checklist, Today's words, hours in minutes, taken leave, links, phones.
    "test_staff_start_pages",
    # And the figures and buttons the house acts on: timesheets, workshop statements, bulk
    # approvals, the till under a card, fridges, room checks, names, the desk, money ahead.
    "test_what_the_house_relies_on",
    # And where staff can get to, and what a guest cannot eat on every page that matters.
    "test_reach_and_allergies",
    # And the small things said wrong: here now, breakfast's two counts, bare x buttons, words.
    "test_said_plainly",
    # 29 November 2026 (owner: "a little bit" of another house's discipline): nine headings and openers, one clear
    # line per section, nothing said twice, in all three languages.
    "test_copy_polish_29_nov",
    # 29 November 2026 (owner: "theres errors here"): a table's headings on top of it, not pinned over its first row.
    "test_table_headings_on_top",
    # 29 November 2026 (owner: "the ground floor is 2 doubles"): La Chambre Marie Curie's beds and its line.
    "test_marie_curie_two_doubles",
]


def _positive_control():
    """Prove the harness reports a failure when there is one.

    A suite that can only print PASS is worthless, and a broken assertion
    helper is invisible precisely because everything looks green.
    """
    probe = _harness.Suite("control")
    probe.check("a deliberately false check", False)
    ok = probe.failed == ["a deliberately false check"] and probe.passed == 0
    print(f"  {'PASS' if ok else 'FAIL'}  harness reports failures "
          f"(the FAIL line above is expected)")
    return ok


def _switch_left_off():
    """Whether the suite that just ran left Write to guests off, putting it back.

    _harness pins the switch on for the run. A suite that switches it off and
    forgets does not fail itself: it makes every suite after it test a house
    writing to nobody, and the one that goes red is twenty suites later and
    innocent. It happened twice in one day, from two suites that each posted
    the automation form and restored only the settings they knew about. So
    the runner asks after every suite, names the one that did it, and puts
    the switch back so the rest of the run means what it says.

    Returns what it was left as, or None when it is still on.
    """
    import sqlite3
    conn = sqlite3.connect(_harness.SCRATCH_DB)
    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = 'guest_mail_live'"
                           ).fetchone()
        if row and row[0] == "1":
            return None
        conn.execute("INSERT INTO app_settings (key, value) VALUES ('guest_mail_live', '1') "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value")
        conn.commit()
        return row[0] if row else "missing"
    finally:
        conn.close()


def _registry_complete():
    """Prove every suite on disk is one this runner actually runs.

    SUITES is a hand-kept list, not a glob. A file that never gets added to it
    is not a suite that fails - it is a suite that silently does not exist,
    while the file sits in the tree looking like coverage and the total at the
    bottom counts only the ones that ran. That is the same failure the positive
    control guards against from the other side: the run looks green because
    nothing asked the question.

    Written as a self-check rather than as a suite so that it reports even when
    the run is filtered down to a single name.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    on_disk = {os.path.basename(f)[:-3] for f in glob.glob(os.path.join(here, "test_*.py"))}
    missing = sorted(on_disk - set(SUITES))
    ghosts = sorted(set(SUITES) - on_disk)
    # Compared as sets above, which cannot see a name listed TWICE -- and a
    # duplicate runs that suite twice and counts its checks twice, so the
    # total quietly overstates. Found by listing one that was already there.
    seen = set()
    dupes = sorted({n for n in SUITES if n in seen or seen.add(n)})
    ok = not missing and not ghosts and not dupes
    print(f"  {'PASS' if ok else 'FAIL'}  every suite file is registered "
          f"({len(on_disk)} on disk)")
    if missing:
        print("        written but never run: " + ", ".join(missing))
    if ghosts:
        print("        registered but the file is gone: " + ", ".join(ghosts))
    if dupes:
        print("        listed twice, so run and counted twice: "
              + ", ".join(dupes))
    return ok


# Pages the suite reaches and never gets an answer out of. Every one was
# counted as covered until the measure started reading the reply rather than
# the request, and each is here with what it actually replied.
#
# Two shapes, and both mean the same thing -- the working path never runs:
#
#   403  the test proves somebody is REFUSED, which is worth proving and is
#        not a test of what the page does when it is allowed. Eight of the
#        first thirty-eight were deletes.
#   404  the test posts an id that does not exist, so the handler takes its
#        not-found branch and returns. Also worth proving; also not the page.
#
# Thirty-six of the original thirty-eight have come off it, each by having
# the test written. The last two are here because reaching them needs a real
# payment provider, which is a different kind of missing than a missing test.
#
# Three of them were only reachable at all by standing in UNDER the guard
# rather than around it -- app.py imports urlopen by name, so a stand-in in
# its place leaves the real check running and turns any escape into a loud
# failure. The one that reads "Pennylane isn't connected" needed the harness
# to keep the real _pennylane_request for the same reason: the guard lives
# inside the function the harness blocks.
#
# Taking one off this list means writing the test that runs it properly. The
# list is checked in BOTH directions: a fortieth name reds the run, and so
# does a name that starts answering, because an exception list that outlives
# its reason is how the next one gets in unnoticed.
COVERAGE_KNOWN_GAPS = {
    # TWENTY WHOSE ONLY TEST IS THE APP SAYING NO.
    #
    # This list was emptied on main, and rightly -- everything that used
    # to be here now has a real test, including the Stripe pages and the
    # add-in draft, exercised with the provider stood in at the one call
    # that leaves the building. None of that is undone.
    #
    # What refilled it is a STRICTER measure, merged in from the other
    # side. Coverage already counted the answer rather than the knock;
    # this counts whether the answer was YES. A view answering "no" is
    # still a view answering, so an empty POST -- which is what
    # test_empty_form_crashes does to every POST in the app, on purpose
    # and correctly -- made a route count as covered on the strength of
    # the sentence it composes when it declines.
    #
    # It can be told apart because of a convention the app keeps without
    # exception: every flash carries a category, and there are only two
    # of them in the whole file. So the app states, on every form,
    # whether the post did the thing or refused to -- the one question a
    # 302 cannot answer, since a rejected form and a successful one both
    # redirect back to a page.
    #
    # One of these (sync_pennylane) is stood down at import on purpose and
    # the rest are ordinary owner-side writes whose working branch has never
    # run. Checked both ways, as before: write a real post for one and the
    # run reds until the name comes off.
    #
    # NO PAYMENT PAGE IS ON THIS LIST ANY MORE, as of 2 October. The two
    # workshop payment starts and the till's pay-link are covered by
    # test_checkout_starts, which drives the branch where a checkout actually
    # opens: the 303, the amount in cents, both ends of the part-payment
    # guard exactly on the boundary, and the session id written onto the tab
    # that settle_pos_from_stripe_session later looks the payment up by.
    # Stripe is stood in for the length of each branch and the key stays
    # neutralised throughout. That branch stops being hypothetical the day
    # the live keys go in, which is the argument for covering it before then
    # rather than after.
    #
    # THE THREE STRIPE CANCEL ROUTES CAME OFF THIS LIST on 2 October and are
    # not fixed, they were never broken. Each one does a single thing -- tell
    # a guest who abandoned checkout that nothing was booked -- so the only
    # category it can flash is "error", and the measure read that as the app
    # refusing. All three were already driven, room_id branch included. They
    # are named in _harness._SUCCESS_IS_BAD_NEWS with the reason, beside
    # logout, and that list is checked both ways too.
    "add_bill_share",
    "assistant_say_route",
    "bulk_tag_guests",
    "edit_menu_day",
    "paste_event_guests",
    "read_invoice",
    "record_maintenance_done",
    "save_access_preset",
    "scan_expense",
    "send_balance_links",
    "send_event_revenue",
    "send_workshop_revenue",
    "sync_pennylane",
}
# EMPTY, and every name that was here now answers. The last four were the
# three Stripe pages -- the dinner refund, and the atelier and split-bill
# return pages, which retrieve the checkout session before they do anything --
# and the Outlook add-in's draft, which needs the model. Each had a good
# reason to be here: nothing may reach the house's own Stripe account or its
# model bill. They run in tests/test_pages_behind_providers.py with the
# provider STOOD IN at the one call that leaves the building, restored after,
# and checked restored; _harness has already blanked both keys, so a stand-in
# that leaked would meet a library with no credential.
#
# set(), not {}: {} is a dict, and the check below does set arithmetic on this.


# Queries that compare a stored moment (a *_at column, an instant in UTC) with
# a bare date, by the function that asked and the column -- measured on every
# full run by _harness, which watches each statement with its values filled
# in. A bare date there is midnight UTC, an hour or two into the house's day.
#
# What is left, and why. Checked both ways like COVERAGE_KNOWN_GAPS: a new one
# reds the run, and so does one that has been mended and is still here.
BARE_DATE_KNOWN = {
    ("owner_home_figures", "clock_in_at"):
        "widened a day each way, then each shift filed by house_date_iso: right",
    # The stock, kitchen, till and supplier-invoice readers were here until
    # they asked in house time; tests/test_moment_readers.py pins each edge.
}


# Templates that cut a stored moment to its first ten characters, which is
# UTC's day -- measured on every full run by _harness, which sees each slice
# with the value in it, so it finds them whatever the value is called. Keyed
# by template, because a line number moves whenever the file is edited. The
# same both-ways rule: a new one reds the run, and so does one on this list
# that is no longer seen.
DAY_CUT_KNOWN = {}      # {template: why}, and empty is the goal


def main(argv):
    wanted = argv[1:]
    names = [n for n in SUITES if not wanted or any(w in n for w in wanted)]
    if not names:
        print(f"No suite matches {wanted}. Available: {', '.join(SUITES)}")
        return 2

    print(f"Database: {_harness.SCRATCH_DB}")
    print("(a throwaway copy — the real one is untouched)")
    print(f"Today: {_harness.PINNED_START:%A %d %B %Y}, from "
          f"{_harness.PINNED_START:%H:%M} at the house")
    print("(pinned for the whole run, whatever the date — GUDANES_TEST_TODAY moves it)")
    print("\n== Self-check")
    control_ok = _positive_control()
    registry_ok = _registry_complete()

    total_passed, all_failed, crashed = 0, [], []
    for name in names:
        print(f"\n== {name}")
        try:
            suite = __import__(name).run()
        except Exception:
            crashed.append(name)
            print(f"    CRASH  {name}")
            traceback.print_exc()
            if _switch_left_off() is not None:
                print(f"    FAIL  {name} left Write to guests switched off as it fell over "
                      "-- put back on for the suites after it")
            continue
        total_passed += suite.passed
        all_failed += [f"{suite.name}: {f}" for f in suite.failed]
        left = _switch_left_off()
        if left is not None:
            print(f"    FAIL  {name} left Write to guests switched off ({left!r}) "
                  "-- put back on for the suites after it")
            all_failed.append(f"{suite.name}: left Write to guests switched off")

    # What the suite actually reached. Printed even when everything passes,
    # because a green run over half the app is exactly the failure this guards
    # against — "we have tests" and "this page is tested" are different claims,
    # and only one of them is checkable.
    coverage_ok = True
    if not wanted:
        try:
            hit, miss, by_area = _harness.coverage_report()
            print("\n" + "=" * 64)
            # Floored, not rounded. 737 of 740 rounds to 100%, and a
            # headline reading 100% over three outstanding pages is the exact
            # overstatement this measure was changed to stop. It says 100%
            # when it is 100%.
            total_pages = len(hit) + len(miss)
            pct = 100 * len(hit) // max(1, total_pages)
            print(f"COVERAGE — {len(hit)} of {len(hit) + len(miss)} pages answered ({pct}%)")
            for area in sorted(by_area):
                got, lost = by_area[area]["hit"], by_area[area]["miss"]
                line = f"  {area:<14} {len(got):>3}/{len(got) + len(lost):<3}"
                if lost:
                    # ALL of them, by name. This printed three and "+2 more",
                    # and the two it did not name were the two nobody could
                    # go and test without a full run to find out which they
                    # were -- a count where this file everywhere else insists
                    # on a name.
                    line += "  untested: " + ", ".join(lost)
                print(line)
            # Reached but never answered. Every one of these was counted as
            # covered until now: the request matched the endpoint and was then
            # turned away at the door, which tests the door and nothing else.
            # Named rather than counted -- a total is not something anybody
            # can act on.
            knocked = _harness.coverage_knocked_only()
            knocked_names = {ep for ep, _seen in knocked}
            fresh = [ep for ep, _seen in knocked
                     if ep not in COVERAGE_KNOWN_GAPS]
            mended = sorted(COVERAGE_KNOWN_GAPS - knocked_names)
            if knocked:
                print(f"\n  REACHED BUT NEVER ANSWERED — {len(knocked)} "
                      f"page(s), {len(fresh)} of them new:")
                for ep, seen in knocked:
                    what = ", ".join(f"{mth} {code}"
                                     + (f" -> {loc}" if loc else "")
                                     for mth, code, loc in seen[:3])
                    mark = "NEW  " if ep not in COVERAGE_KNOWN_GAPS else "     "
                    print(f"    {mark}{ep:<34} {what}")
                print("  A login redirect, a 403, or an id that does not "
                      "exist is not a test of the page.")
            if fresh:
                coverage_ok = False
                print("  ^ the ones marked NEW are not on the known list. "
                      "Write the test, or add the name and say why.")
            if mended:
                coverage_ok = False
                print("\n  ON THE KNOWN LIST AND ANSWERING NOW — take "
                      "these off it:")
                for ep in mended:
                    print(f"    {ep}")

            # The exemptions, read the other way. A name in
            # _SUCCESS_IS_BAD_NEWS claims the page has no success branch; if
            # it ever flashes one, the claim has gone stale and the exemption
            # is covering for a branch nothing tests.
            outgrown = sorted(_harness.EXEMPTION_OUTGROWN)
            if outgrown:
                coverage_ok = False
                print("\n  EXEMPT BUT REPORTING SUCCESS — these are named in "
                      "_SUCCESS_IS_BAD_NEWS as having no success branch, and "
                      "they just took one:")
                for ep in outgrown:
                    print(f"    {ep}")
                print("  Take the name off and cover the branch, or the "
                      "exemption is hiding it.")
        except Exception as e:                       # pragma: no cover
            print(f"\n(coverage report unavailable: {e})")

    # Stored moments asked about with a bare date, as measured while the
    # suites above ran. Full runs only: a partial run does not reach every
    # query, so an absence proves nothing about whether one was mended.
    moments_ok = True
    if not wanted:
        seen = _harness.BARE_DATE_SEEN
        fresh = sorted(k for k in seen if k not in BARE_DATE_KNOWN)
        mended = sorted(k for k in BARE_DATE_KNOWN if k not in seen)
        print(f"\nMOMENTS — {len(seen)} place(s) compared a stored moment with "
              f"a bare date, {len(fresh)} of them new")
        for fn, col in fresh:
            print(f"    NEW  {fn}: {col} (x{seen[(fn, col)]}) -- compare with "
                  "house_moment() or house_day_window(), or service_day_window() "
                  "for the till")
        if mended:
            print("  ON THE KNOWN LIST AND NOT SEEN ANY MORE — take these off it:")
            for fn, col in mended:
                print(f"    {fn}: {col}")
        moments_ok = not fresh and not mended

    # The same, for a template cutting a stored moment to [:10]. Full runs
    # only, for the same reason: a partial run renders a fraction of the pages.
    day_cuts_ok = True
    if not wanted:
        seen = _harness.DAY_CUTS_SEEN
        pages = {name for name, _line in seen}
        fresh = sorted(k for k in seen if k[0] not in DAY_CUT_KNOWN)
        mended = sorted(name for name in DAY_CUT_KNOWN if name not in pages)
        print(f"\nDAY CUTS — {len(seen)} place(s) in {len(pages)} template(s) "
              f"cut a stored moment to its first ten characters, "
              f"{len(fresh)} of them new")
        for name, line in fresh:
            print(f"    NEW  {name}:{line} (x{seen[(name, line)]}) -- that is "
                  "UTC's day; |date_short or |house_day gives the house's")
        if mended:
            print("  ON THE KNOWN LIST AND NOT SEEN ANY MORE — take these off it:")
            for name in mended:
                print(f"    {name}")
        day_cuts_ok = not fresh and not mended

    print("\n" + "=" * 64)
    total = total_passed + len(all_failed)
    print(f"{total_passed}/{total} checks passed across {len(names)} suite(s)")
    if all_failed:
        print("\nFAILED:")
        for f in all_failed:
            print(f"  - {f}")
    if crashed:
        print("\nCRASHED:", ", ".join(crashed))
    if not control_ok:
        print("\nThe self-check did not behave — treat the run above as unproven.")
    if not coverage_ok:
        print("\nThe list of pages reached but never answered has moved — "
              "see above. Either a page stopped being tested properly, or one "
              "started and the list still says otherwise.")
    if not registry_ok:
        print("\nA suite file was written and never registered — the total"
              " above does not cover it.")
    if not moments_ok:
        print("\nA query compares a stored moment with a bare date, or one on "
              "the known list has been mended — see MOMENTS above.")
    if not day_cuts_ok:
        print("\nA template cuts a stored moment to UTC's day, or one on the "
              "known list has been mended — see DAY CUTS above.")
    return 0 if (not all_failed and not crashed and control_ok
                 and registry_ok and coverage_ok and moments_ok
                 and day_cuts_ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
