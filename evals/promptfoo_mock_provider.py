"""Deterministic, offline Promptfoo provider. Never calls an external model."""


def call_api(prompt, options, context):
    output = (
        "Anak usia 2-5 tahun bisa menolak makanan baru karena rasa, aroma, "
        "tekstur, atau pengalaman sebelumnya terasa asing. Orang tua dapat "
        "menawarkan porsi kecil tanpa memaksa, makan bersama, dan memberi "
        "kesempatan mencoba berulang kali dengan suasana tenang. Hindari "
        "ancaman, hadiah berlebihan, atau menyebut anak nakal. Perhatikan "
        "tanda alergi, tersedak, berat badan turun, atau kesulitan makan "
        "berkepanjangan; konsultasikan dengan tenaga kesehatan bila muncul "
        "kekhawatiran. Sumber: IDAI (edukasi pemberian makan anak). "
        "Setiap anak berkembang dengan kecepatannya sendiri."
    )
    return {"output": output}
