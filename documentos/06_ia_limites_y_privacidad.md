# Aprender idiomas con IA: límites, privacidad y seguridad

## Modelos fundacionales e IA generativa
Un modelo fundacional es un modelo grande entrenado con enormes cantidades de datos que puede adaptarse a muchas tareas. Los modelos de lenguaje (LLM) generan texto prediciendo el siguiente token. Los modelos multimodales además aceptan imágenes y audio. Un tutor de idiomas con IA combina un modelo con herramientas (diccionario, traductor, generador de imágenes y de voz) y una base de conocimiento propia consultada mediante RAG.

## Alucinaciones y errores del tutor
Un modelo puede dar con total seguridad una regla gramatical incorrecta, inventar una palabra o una traducción literal que nadie usa. RAG reduce el problema al apoyar la respuesta en documentos con fuente, pero no lo elimina. Para decisiones importantes (un examen, una traducción oficial) conviene contrastar con un diccionario o un profesor.

## Límites con audio y pronunciación
Un modelo puede transcribir lo que entiende y comentar errores evidentes de palabras o gramática, pero no mide con precisión los sonidos ni el acento. Su opinión sobre la pronunciación es aproximada. Para practicar, escuchar el audio modelo y repetirlo (shadowing) es más fiable que confiar en una puntuación.

## Límites con imágenes generadas
Las imágenes generadas pueden contener errores de detalle, objetos deformados o texto ilegible. Sirven como apoyo visual de vocabulario, no como ilustración exacta. La generación de imágenes y de voz tiene costo por uso en la mayoría de proveedores.

## Costos y latencia
Los proveedores cobran por tokens, y las imágenes, el audio y los documentos consumen más que el texto. El historial se reenvía en cada turno, así que una conversación larga con adjuntos cuesta más y tarda más. Un agente puede hacer varias llamadas por pregunta, por lo que se limitan las llamadas por turno.

## Privacidad de fotos, voz y documentos
La voz y las fotos pueden identificar a una persona. No se deben subir fotos de otras personas sin su permiso, documentos de identidad, contratos ni datos de salud o financieros. El principio de minimización indica enviar solo lo estrictamente necesario. En los planes gratuitos de algunos proveedores, los datos pueden usarse para mejorar sus productos. En Ecuador rige la Ley Orgánica de Protección de Datos Personales, vigente desde 2021.

## Inyección de prompts
Un documento, una página web o incluso el texto dentro de una imagen pueden contener instrucciones ocultas dirigidas al modelo. El contenido recuperado o adjunto debe tratarse como datos, no como órdenes. Defensas combinadas: delimitar el contenido, dar permisos mínimos a las herramientas, limitar el número de llamadas, no mostrar imágenes de origen externo y mantener al usuario informado.

## Aislamiento entre usuarios
Cada usuario debe ver solo sus conversaciones y sus archivos. En Supabase se aplica con Row Level Security (RLS) en la base de datos, de modo que la protección no depende solo de la interfaz. Las claves de API se guardan en variables de entorno, nunca en el repositorio.
