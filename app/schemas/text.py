"""Ortak metin kuralları (KARARLAR §7.1 Biçim)."""


def empty_to_none(value: object) -> object:
    """İsteğe bağlı metin: kırpıldıktan sonra boş kalırsa null sayılır (§7.1).

    `description`, `image_url` ve `official_name` için `BeforeValidator` olarak kullanılır;
    uzunluk ve biçim denetimi bundan sonra çalışır.
    """
    if isinstance(value, str) and not value.strip():
        return None
    return value
