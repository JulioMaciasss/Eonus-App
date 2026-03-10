import mysql.connector
import re
import enum
# para buscar texto
# excp de conexion
class ConnectionError(Exception):
    pass
#error en sql
class SQLError(Exception):
    pass
#evitar duplicados
class DuplicateError(Exception):
    def __init__(self, raw_msg):
        # El mensaje de MySQL suele ser: "Duplicate entry 'X' for key 'tabla.campo'"
        # Usamos regex para buscar lo que hay después de "for key" entre comillas
        match = re.search(r"for key '(.+?)'", str(raw_msg))
        if match:
            # Extraemos el nombre sucio (ej: 'clientes.cif' o 'cif_UNIQUE')
            campo_sucio = match.group(1)

            # Limpieza: Si pone 'clientes.cif', nos quedamos solo con 'cif'
            if "." in campo_sucio:
                self.campo = campo_sucio.split(".")[-1]

            else:
                self.campo = campo_sucio

            # Mensaje bonito para el usuario
            self.message = f"El dato introducido en el campo '{self.campo.upper().split("_")[0]}' ya existe. No se permiten duplicados."
        else:
            self.campo = "Desconocido"
            self.message = "Error de duplicado: Ya existe un registro con esos datos."

        super().__init__(self.message)


class UseDatabase:
    def __init__(self, config: dict):
        self.configuration = config

    def __enter__(self):
        try:
            self.conn = mysql.connector.connect(**self.configuration)
            self.cursor = self.conn.cursor()
            return self.cursor

        except mysql.connector.errors.InterfaceError as err:
            raise ConnectionError(err)
        except mysql.connector.errors.ProgrammingError as err:
            raise ConnectionError(err)
        except Exception as err:
            raise SQLError(err)

    def __exit__(self, exc_type, exc_value, exc_traceback):
        self.conn.commit()
        self.cursor.close()
        self.conn.close()

        if exc_type:
            # Si es un error de Integridad (Duplicados, Claves foráneas...)
            if exc_type is mysql.connector.errors.IntegrityError: #check si es este error y luego particular
                # Código 1062 para error duplicado
                if exc_value.errno == 1062:
                    # Pasamos el mensaje crudo a nuestra clase inteligente
                    raise DuplicateError(exc_value.msg)
                else:
                    raise SQLError(exc_value)
            else:
                raise exc_type(exc_value)

class OpcionesTamano(enum.Enum):
    PEQUENA = "Pequeña"
    MEDIANA = "Mediana"
    GRANDE = "Grande"