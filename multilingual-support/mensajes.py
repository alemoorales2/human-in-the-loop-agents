"""Mensajes ficticios de clientes de Contoso Electrónica (empresa ficticia) para las pruebas.

Todos los nombres, teléfonos, correos, direcciones y pedidos son inventados. Los teléfonos usan
rangos reservados para ficción o ejemplos (07700 900xxx en el Reino Unido) y los correos el dominio example.com.
"""

# Prueba 1 · texto con entidades y datos personales ficticios (inglés, cliente del Reino Unido).
CORREO_EN = (
    "Hello, my name is Oliver Bennett. I ordered a Contoso X200 laptop on 2 December (order CE-48213) "
    "and it arrived yesterday with a cracked screen. Please call me on 07700 900123 or write to "
    "oliver.bennett@example.com. My delivery address is 14 Baker Lane, Manchester M1 4BT."
)

# Pruebas 2 y 3 · mensaje de voz en francés. Es el guion que lee la voz "Thomas" de macOS (say)
# y también la referencia para calcular el WER de la transcripción.
VOZ_FR = {
    "fichero": "mensaje_cliente_fr.wav",
    "voz_say": "Thomas",
    "guion": (
        "Bonjour, je m'appelle Camille Laurent. J'ai reçu hier la commande CE-50342, "
        "mais le casque sans fil ne s'allume pas. Est-ce que je peux l'échanger ? "
        "Vous pouvez me rappeler au 06 12 34 56 78. Merci beaucoup."
    ),
}

# Respuesta que escribe en español la persona del equipo de atención al cliente (prueba 3).
# {nombre} y {pedido} salen del análisis de Azure Language y de la transcripción.
RESPUESTA_ES = (
    "Hola, {nombre}. Sentimos que los auriculares del pedido {pedido} no se enciendan. "
    "Puede cambiarlos sin coste durante los 30 días siguientes a la entrega. "
    "Le hemos enviado por correo una etiqueta de devolución y recibirá unos auriculares nuevos "
    "en un plazo de 3 a 5 días laborables."
)

# Prueba 4 · traducción (alemán -> español) con una traducción de referencia hecha por una persona.
CORREO_DE = (
    "Guten Tag, ich habe am 5. Dezember die Bestellung CE-51077 aufgegeben, aber das Paket ist noch nicht "
    "angekommen. Laut Sendungsverfolgung liegt es seit drei Tagen im Verteilzentrum in Köln. "
    "Können Sie mir bitte sagen, wann es geliefert wird?"
)
REFERENCIA_DE_ES = (
    "Buenos días: el 5 de diciembre hice el pedido CE-51077, pero el paquete todavía no ha llegado. "
    "Según el seguimiento del envío, lleva tres días en el centro de distribución de Colonia. "
    "¿Pueden decirme, por favor, cuándo me lo entregarán?"
)
