from rest_framework import serializers
from apps.analytics.services import processing_status
from apps.documents.models import PitchDeck, DECK_DOWNLOAD_NAME
from common.validators import get_max_deck_size_bytes



class DeckSerializer(serializers.ModelSerializer):
    # Сохраняем алиасы для полной обратной совместимости с фронтендом и тестами:
    size = serializers.IntegerField(source="file_size_bytes", read_only=True)
    status = serializers.CharField(source="processing_state", read_only=True)
    processing_status = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    
    class Meta:
        model = PitchDeck
        fields = (
            "id",
            "file_name",
            "size",
            "file_size_bytes",
            "status",
            "processing_state",
            "uploaded_at",
            "processing_status",
            "keep_original",
        )
        read_only_fields = fields

    def get_processing_status(self, obj) -> str:
        return processing_status(obj) or obj.processing_state
    
    def get_file_name(self, obj):
        return DECK_DOWNLOAD_NAME



class DeckUploadSerializer(serializers.Serializer):
    file = serializers.FileField(
        allow_empty_file=True,
        error_messages={
            "empty": "deck_empty",
            "required": "deck_empty",
        },
    )
    
    def validate_file(self, value):
        # 1. Размер: единый источник истины (PlatformConfig -> дефолт из settings)
        if value.size > get_max_deck_size_bytes():
            raise serializers.ValidationError("deck_too_large")

        # 2. ПРОВЕРКА НА ПУСТОЙ ФАЙЛ
        if not value or getattr(value, "size", 0) == 0:
            raise serializers.ValidationError("deck_empty")

        # 3. ПРОВЕРКА РАСШИРЕНИЯ (.pdf)
        name = getattr(value, "name", "").lower()
        if not name.endswith(".pdf"):
            raise serializers.ValidationError("deck_not_pdf")

        # 4. ПРОВЕРКА CONTENT-TYPE
        content_type = getattr(value, "content_type", "")
        if content_type and content_type.lower() not in (
            "application/pdf",
            "application/x-pdf",
            "binary/octet-stream",
            "application/octet-stream",
        ):
            raise serializers.ValidationError("deck_not_pdf")

        # 5. ПРОВЕРКА СИГНАТУРЫ (%PDF-)
        value.seek(0)
        head = value.read(5)
        value.seek(0)
        if head != b"%PDF-":
            raise serializers.ValidationError("deck_not_pdf")

        # 6. ПРОВЕРКА НА ПАРОЛЬ И ПОВРЕЖДЁННЫЙ PDF
        value.seek(0)
        raw_bytes = value.read()
        value.seek(0)

        try:
            import pymupdf
        except ImportError:
            pymupdf = None

        if pymupdf is None:
            if b"/Encrypt" in raw_bytes:
                raise serializers.ValidationError("deck_password_protected")
            if b"%%EOF" not in raw_bytes:
                raise serializers.ValidationError("deck_corrupted")
            return value

        try:
            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
        except Exception:
            raise serializers.ValidationError("deck_corrupted")

        try:
            if doc.needs_pass or doc.is_encrypted and not doc.authenticate(""):
                raise serializers.ValidationError("deck_password_protected")
            if doc.page_count == 0:
                raise serializers.ValidationError("deck_corrupted")
        finally:
            doc.close()

        return value





    