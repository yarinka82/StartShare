"""
Seeds all reference dictionaries into the database (idempotent):
- Countries
- Sectors
- Stages
- Business Models
-REPORT TYPES
- Investor Types
"""

from django.core.management.base import BaseCommand
from common.models import BusinessModel, Country, Sector, Stage
from apps.accounts.models import ReportType
from apps.investors.models import DeclineReason, InvestorType

# ------------------ 1. COUNTRIES ------------------
COUNTRIES_INITIAL = [
    # (code, name_de, name_en, sort_order)
    # DACH
    ("DE", "Deutschland", "Germany", 1),
    ("AT", "Österreich", "Austria", 2),
    ("CH", "Schweiz", "Switzerland", 3),
    # Остальные страны ЕС (по алфавиту, англ. названия)
    ("BE", "Belgien", "Belgium", 4),
    ("BG", "Bulgarien", "Bulgaria", 5),
    ("HR", "Kroatien", "Croatia", 6),
    ("CY", "Zypern", "Cyprus", 7),
    ("CZ", "Tschechien", "Czechia", 8),
    ("DK", "Dänemark", "Denmark", 9),
    ("EE", "Estland", "Estonia", 10),
    ("FI", "Finnland", "Finland", 11),
    ("FR", "Frankreich", "France", 12),
    ("GR", "Griechenland", "Greece", 13),
    ("HU", "Ungarn", "Hungary", 14),
    ("IE", "Irland", "Ireland", 15),
    ("IT", "Italien", "Italy", 16),
    ("LV", "Lettland", "Latvia", 17),
    ("LT", "Litauen", "Lithuania", 18),
    ("LU", "Luxemburg", "Luxembourg", 19),
    ("MT", "Malta", "Malta", 20),
    ("NL", "Niederlande", "Netherlands", 21),
    ("PL", "Polen", "Poland", 22),
    ("PT", "Portugal", "Portugal", 23),
    ("RO", "Rumänien", "Romania", 24),
    ("SK", "Slowakei", "Slovakia", 25),
    ("SI", "Slowenien", "Slovenia", 26),
    ("ES", "Spanien", "Spain", 27),
    ("SE", "Schweden", "Sweden", 28),
]

assert len(COUNTRIES_INITIAL) == 28

# ------------------ 2. SECTORS ------------------
SECTORS_INITIAL = [
    # (code, name_de, name_en, sort_order, is_other)
    ("fintech", "FinTech", "FinTech", 1, False),
    ("insurtech", "InsurTech", "InsurTech", 2, False),
    ("healthtech-medtech", "HealthTech & MedTech", "HealthTech & MedTech", 3, False),
    ("biotech", "BioTech", "BioTech", 4, False),
    ("ai-data", "KI & Daten", "AI & Data", 5, False),
    ("cybersecurity", "Cybersecurity", "Cybersecurity", 6, False),
    ("enterprise-software", "Enterprise Software", "Enterprise Software", 7, False),
    ("deeptech-hardware", "DeepTech & Hardware", "DeepTech & Hardware", 8, False),
    ("industrie-4-0", "Industrie 4.0", "Industry 4.0", 9, False),
    ("climatetech-energy", "ClimateTech & Energie", "ClimateTech & Energy", 10, False),
    ("mobility-logistics", "Mobilität & Logistik", "Mobility & Logistics", 11, False),
    ("proptech-contech", "PropTech & ConTech", "PropTech & ConTech", 12, False),
    ("foodtech-agritech", "FoodTech & AgriTech", "FoodTech & AgriTech", 13, False),
    ("ecommerce-retailtech", "E-Commerce & RetailTech", "E-Commerce & RetailTech", 14, False),
    ("edtech", "EdTech", "EdTech", 15, False),
    ("hr-tech", "HR Tech", "HR Tech", 16, False),
    ("legaltech-regtech", "LegalTech & RegTech", "LegalTech & RegTech", 17, False),
    ("media-entertainment-gaming", "Medien, Entertainment & Gaming", "Media, Entertainment & Gaming", 18, False),
    ("travel-hospitality", "Reisen & Gastgewerbe", "Travel & Hospitality", 19, False),
    ("other", "Sonstiges", "Other", 99, True),
]

# ------------------ 3. STAGES ------------------
STAGES_INITIAL = [
    # (code, name_de, name_en, sort_order)
    ("pre-seed", "Pre-Seed", "Pre-Seed", 1),
    ("seed", "Seed", "Seed", 2),
    ("series-a", "Series A", "Series A", 3),
    ("series-b", "Series B", "Series B", 4),
    ("series-c-plus", "Series C und später", "Series C and later", 5),
]

# ------------------ 4. BUSINESS MODELS ------------------
BUSINESS_MODELS_INITIAL = [
    # (code, name_de, name_en, sort_order, is_other)
    ("saas-subscription", "SaaS & Abo-Modell", "SaaS & Subscription", 1, False),
    ("marketplace-platform", "Marktplatz & Plattform", "Marketplace & Platform", 2, False),
    ("ecommerce-d2c", "E-Commerce & D2C", "E-Commerce & D2C", 3, False),
    ("hardware-sales", "Hardware-Verkauf", "Hardware Sales", 4, False),
    ("licensing", "Lizenzmodell", "Licensing", 5, False),
    ("services", "Dienstleistung", "Professional Services", 6, False),
    ("transaction-fee", "Transaktionsmodell", "Transaction Fee", 7, False),
    ("other", "Sonstiges", "Other", 99, True),
]

# ------------------ 5. REPORT TYPES (DSA «Melden») ------------------
REPORT_TYPES_INITIAL = [
    # (code, name_de, name_en, sort_order); коды совпадают с REPORT_REASONS на фронте
    ("fraud_scam", "Betrug / Scam", "Fraud / scam", 10),
    ("misleading_metrics", "Irreführende Kennzahlen", "Misleading metrics", 20),
    ("ip_infringe", "Verletzung von Urheber- oder Schutzrechten", "Intellectual property infringement", 30),
    ("illegal_content", "Rechtswidrige Inhalte", "Illegal content", 40),
    ("other", "Sonstiges", "Other", 99),
]


# ------------------ 6. INVESTOR TYPES ------------------
INVESTOR_TYPES_INITIAL = [
    # (code, name_de, name_en, sort_order)
    ("business-angel", "Business Angel", "Business Angel", 1),
    ("vc", "Venture Capital Fonds", "Venture Capital", 2),
    ("family-office", "Family Office", "Family Office", 3),
    ("accelerator-incubator", "Accelerator", "Accelerator", 4),
    ("other", "Sonstiges", "Other", 99),
]

DECLINE_REASONS_INITIAL = [
    # code, name_de, name_en, sort_order
    ("sector", "Branche passt nicht", "Sector does not fit", 10),
    ("stage", "Phase passt nicht", "Stage does not fit", 20),
    ("country", "Land passt nicht", "Country does not fit", 30),
    ("ticket", "Ticketgröße passt nicht", "Ticket size does not fit", 40),
    ("team", "Team überzeugt nicht", "Team is not convincing", 50),
    ("metrics", "Kennzahlen überzeugen nicht", "Metrics are not convincing", 60),
    ("other", "Sonstiges", "Other", 70),
]



class Command(BaseCommand):
    help = "Seeds all reference dictionaries (idempotent)."

    def handle(self, *args, **options):
        
        for code, name_de, name_en, sort_order in DECLINE_REASONS_INITIAL:
            DeclineReason.objects.update_or_create(
                code=code,
                defaults={"name_de": name_de, "name_en": name_en, "sort_order": sort_order, "is_active": True},
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(DECLINE_REASONS_INITIAL)} DECLINE_REASONS"))
        
        # 1. Countries
        for code, name_de, name_en, sort_order in COUNTRIES_INITIAL:
            Country.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(COUNTRIES_INITIAL)} Countries"))

        # 2. Sectors
        for code, name_de, name_en, sort_order, is_other in SECTORS_INITIAL:
            Sector.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_other": is_other,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(SECTORS_INITIAL)} Sectors"))

        # 3. Stages
        for code, name_de, name_en, sort_order in STAGES_INITIAL:
            Stage.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(STAGES_INITIAL)} Stages"))

        # 4. Business Models
        for code, name_de, name_en, sort_order, is_other in BUSINESS_MODELS_INITIAL:
            BusinessModel.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_other": is_other,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(BUSINESS_MODELS_INITIAL)} Business Models"))
        
        # 5. Report Types
        for code, name_de, name_en, sort_order in REPORT_TYPES_INITIAL:
            ReportType.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(REPORT_TYPES_INITIAL)} Report Types"))


        # 6. Investor Types
        for code, name_de, name_en, sort_order in INVESTOR_TYPES_INITIAL:
            InvestorType.objects.update_or_create(
                code=code,
                defaults={
                    "name_de": name_de,
                    "name_en": name_en,
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"✓ Seeded {len(INVESTOR_TYPES_INITIAL)} Investor Types"))

        self.stdout.write(self.style.SUCCESS("\nAll reference dictionaries successfully seeded! 🚀"))

## python manage.py seed_dictionaries