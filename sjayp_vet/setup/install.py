import frappe

SETTINGS_DEFAULTS = {
	"commission_percent": 15,
	"hold_minutes": 15,
	"min_checkout_minutes": 5,
	"max_active_holds": 2,
	"join_window_minutes": 10,
	"no_show_grace_minutes": 15,
	"refund_cutoff_hours": 6,
	"reschedule_cutoff_hours": 1,
	"max_free_reschedules": 1,
	"chat_window_days": 7,
	"payout_weekday": "Monday",
	"payout_delay_hours": 72,
	"strike_limit": 3,
	"strike_window_days": 90,
	"booking_lead_minutes": 60,
	"booking_horizon_days": 30,
}

# species: (is_livestock, breeds)
SPECIES = {
	"Dog": (
		0,
		[
			"Mixed / Local",
			"German Shepherd",
			"Rottweiler",
			"Boerboel",
			"Caucasian Shepherd",
			"Lhasa Apso",
			"Labrador Retriever",
			"American Bully",
			"Chihuahua",
			"Basenji",
		],
	),
	"Cat": (0, ["Mixed / Local", "Persian", "Siamese", "Maine Coon"]),
	"Rabbit": (0, ["Mixed / Local", "New Zealand White", "Californian", "Chinchilla"]),
	"Poultry": (1, ["Broiler", "Layer", "Noiler", "Local Chicken", "Turkey", "Duck", "Guinea Fowl"]),
	"Goat": (1, ["West African Dwarf", "Red Sokoto", "Sahel", "Boer"]),
	"Sheep": (1, ["West African Dwarf", "Yankasa", "Uda", "Balami"]),
	"Cattle": (1, ["White Fulani", "Red Bororo", "Sokoto Gudali", "N'Dama", "Muturu"]),
	"Pig": (1, ["Mixed / Local", "Large White", "Landrace", "Duroc"]),
	"Fish": (1, ["African Catfish", "Tilapia"]),
}

SPECIALTIES = [
	"Small Animal Medicine",
	"Livestock Medicine",
	"Poultry Medicine",
	"Aquaculture",
	"Exotic Pets",
	"Dermatology",
	"Nutrition",
	"Behaviour",
	"Surgery (Advisory)",
]

CONSULTATION_TYPES = [
	{
		"type_name": "General Consult",
		"duration_minutes": 30,
		"requires_pet": 1,
		"allows_prescription": 1,
		"requires_parent_consult": 0,
		"min_fee": 5000,
		"max_fee": 50000,
		"description": "Full consultation about a specific animal.",
	},
	{
		"type_name": "Follow-up",
		"duration_minutes": 15,
		"requires_pet": 1,
		"allows_prescription": 1,
		"requires_parent_consult": 1,
		"min_fee": 2000,
		"max_fee": 20000,
		"description": "Follow-up on an earlier consult with the same vet.",
	},
	{
		"type_name": "General Advice",
		"duration_minutes": 15,
		"requires_pet": 0,
		"allows_prescription": 0,
		"requires_parent_consult": 0,
		"min_fee": 2000,
		"max_fee": 15000,
		"description": "Pre-adoption, husbandry or farm questions. No prescriptions; referrals allowed.",
	},
]

# (drug name, class, controlled) — a starter list; have a vet review it before launch
DRUGS = [
	("Amoxicillin", "Antibiotic", 0),
	("Amoxicillin-Clavulanate", "Antibiotic", 0),
	("Oxytetracycline", "Antibiotic", 0),
	("Doxycycline", "Antibiotic", 0),
	("Enrofloxacin", "Antibiotic", 0),
	("Metronidazole", "Antibiotic", 0),
	("Tylosin", "Antibiotic", 0),
	("Ivermectin", "Antiparasitic", 0),
	("Albendazole", "Anthelmintic", 0),
	("Fenbendazole", "Anthelmintic", 0),
	("Praziquantel", "Anthelmintic", 0),
	("Levamisole", "Anthelmintic", 0),
	("Diminazene Aceturate", "Antiprotozoal", 0),
	("Amprolium", "Anticoccidial", 0),
	("Meloxicam", "NSAID", 0),
	("Carprofen", "NSAID", 0),
	("Prednisolone", "Corticosteroid", 0),
	("Chlorpheniramine", "Antihistamine", 0),
	("Oral Rehydration Salts", "Supportive", 0),
	("Multivitamin", "Supplement", 0),
	("Ketamine", "Anaesthetic", 1),
	("Diazepam", "Sedative", 1),
	("Tramadol", "Opioid analgesic", 1),
	("Butorphanol", "Opioid analgesic", 1),
	("Pentobarbital", "Euthanasia agent", 1),
]


def after_install():
	seed()


def seed():
	"""Idempotent: fills only what is missing, never overwrites admin edits."""
	_seed_settings()
	_seed_species_and_breeds()
	for name in SPECIALTIES:
		_insert_if_missing("Vet Specialty", name, {"specialty_name": name})
	for row in CONSULTATION_TYPES:
		_insert_if_missing("Consultation Type", row["type_name"], row)
	for name, drug_class, controlled in DRUGS:
		_insert_if_missing(
			"Vet Drug", name, {"drug_name": name, "drug_class": drug_class, "controlled": controlled}
		)


def _seed_settings():
	# Only fields with a stored row count as set; an unsaved Single reads numbers back as 0.
	stored = frappe.db.get_singles_dict("Telemedicine Settings")
	missing = {k: v for k, v in SETTINGS_DEFAULTS.items() if k not in stored}
	if missing:
		settings = frappe.get_single("Telemedicine Settings")
		settings.update(missing)
		settings.save(ignore_permissions=True)


def _seed_species_and_breeds():
	for species, (is_livestock, breeds) in SPECIES.items():
		_insert_if_missing("Species", species, {"species_name": species, "is_livestock": is_livestock})
		for breed in breeds:
			if not frappe.db.exists("Breed", {"breed_name": breed, "species": species}):
				frappe.get_doc({"doctype": "Breed", "breed_name": breed, "species": species}).insert(
					ignore_permissions=True
				)


def _insert_if_missing(doctype, name, values):
	if not frappe.db.exists(doctype, name):
		frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)
