"""Cache helpers."""

import json


class JSONSerializer:
    """Store cache values as JSON.

    Django's Redis cache uses pickle by default, which would let anyone able to
    write to Redis run code in the app. JSON only ever produces plain data.
    """

    def dumps(self, value):
        return json.dumps(value)

    def loads(self, data):
        return json.loads(data)
