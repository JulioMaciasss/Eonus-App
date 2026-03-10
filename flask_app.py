import time
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required
from models import db, Users
from DBcm import UseDatabase, ConnectionError, SQLError, DuplicateError
from constans import dbconfig
from constans import LISTA_COMUNIDADES
import os
from werkzeug.utils import secure_filename
import shutil # Para mover archivos de temp a final

# excepcion de validacion para que no halla nulos, se crea aqui porque son d logica
class ValidationError(Exception):
    pass

app = Flask(__name__)
app.config['dbconfig'] = dbconfig
# Formato: mysql+mysqlconnector://USUARIO:CONTRASEÑA@HOST/BASE_DE_DATOS
app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"mysql+mysqlconnector://{os.getenv('DB_USER', 'root')}:{os.getenv('DB_PASSWORD', '')}@{os.getenv('DB_HOST', '127.0.0.1')}/{os.getenv('DB_NAME', 'eonusbase')}"
)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "cambia_esto")

#config para el modulo de facturas
UPLOAD_FOLDER = 'static/uploads/facturas'
TEMP_FOLDER = 'static/uploads/temp'  # carpeta temporal para una vez generada se pregunte si quiere descartarla o no
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['TEMP_FOLDER'] = TEMP_FOLDER
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True) #me aseguro de que existe
os.makedirs(app.config['TEMP_FOLDER'], exist_ok=True) # Creamos la carpeta temp

#verifico si tiene las extensiones permitidas
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

login_manager = LoginManager()
login_manager.init_app(app)

@login_manager.user_loader
def load_user(idusuarios):
    return Users.query.get(int(idusuarios))

db.init_app(app)

# --- BLOQUE DE ARRANQUE ---
with app.app_context():
    # Crea las tablas necesarias si no existen (sin logs ruidosos)
    db.create_all()


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nombre_usu_form = request.form.get("nombre_usu")
        password_hash_form = request.form.get("password_hash")

        user = Users.query.filter_by(nombre_usu=nombre_usu_form).first()

        if user and user.password_hash == password_hash_form:
            login_user(user)
            return redirect(url_for("home"))
        else:
            flash("Usuario o contraseña incorrectos", "error")
            return render_template("login.html")

    return render_template("login.html")


@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            usuario = request.form.get("nombre_usu")
            email = request.form.get("email")
            password = request.form.get("password_hash")

            #rellenar todos los campos
            if not usuario or not email or not password:
                raise ValidationError("Todos los campos son obligatorios.")

            nuevo_usuario = Users(
                nombre_usu=usuario,
                password_hash=password,
                email=email,
            )

            db.session.add(nuevo_usuario)
            db.session.commit()

            flash("✅ Usuario añadido con éxito.", "success")
            return redirect(url_for("login"))

        # Capturamos nuestras excepciones
        except ValidationError as e:
            flash(f"Error de validación: {e}", "error")
            return redirect(url_for('register'))
        except Exception as e:
            flash(f"Error al registrar en base de datos: {e}", "error")
            return redirect(url_for('register'))

    return render_template("sign_up.html")


# ==========================================
# GESTIÓN DE CLIENTES
# ==========================================

@app.route('/consultarClientes', methods=['GET', 'POST'])
@login_required
def consultarClientes():
    try:
        # recogemos los filtros
        filtro_ca = request.args.get('ca', '')
        filtro_desde = request.args.get('desde', '')
        filtro_hasta = request.args.get('hasta', '')

        with UseDatabase(app.config['dbconfig']) as cursor:
            # construye dinamicamente la ejecucion
            _SQL = """
                    SELECT idclientes, nombre_fiscal, nombre_cliente, cif, 
                           direccion, sector, tamano_empresa, email_empresa, CA, CP, fecha_alta
                    FROM clientes
                    WHERE 1=1
                """
            params = []

            #añado a params los filtros
            if filtro_ca:
                _SQL += " AND CA = %s"
                params.append(filtro_ca)

            if filtro_desde:
                _SQL += " AND fecha_alta >= %s"
                params.append(filtro_desde)

            if filtro_hasta:
                _SQL += " AND fecha_alta <= %s"
                params.append(filtro_hasta)

            #ordeno para mostrar en order
            _SQL += " ORDER BY nombre_fiscal ASC"

            #con params relleno los datos de parametros de forma segura en vez del %s
            cursor.execute(_SQL, tuple(params))
            data = cursor.fetchall()

            #proceso los resuktados
            lista_clientes = []
            nombres_columnas = ['idclientes', 'nombre_fiscal', 'nombre_cliente', 'cif',
                                'direccion', 'sector', 'tamano_empresa', 'email_empresa', 'CA', 'CP', 'fecha_alta']
            #preparo para el html
            for fila in data:
                cliente_dict = dict(zip(nombres_columnas, fila))
                if cliente_dict['fecha_alta']:
                    cliente_dict['fecha_str'] = cliente_dict['fecha_alta'].strftime('%Y-%m-%d')
                else:
                    cliente_dict['fecha_str'] = ''
                lista_clientes.append(cliente_dict)

            # Obtener lista de comunidades donde ya hay empresas PARA EL FILTRO
            cursor.execute("SELECT DISTINCT CA FROM clientes WHERE CA IS NOT NULL AND CA != '' ORDER BY CA")
            data_ca = cursor.fetchall()
            comunidades_filtro = [row[0] for row in data_ca]

        return render_template("consultar_clientes.html",
                               clientes=lista_clientes,
                               comunidades=LISTA_COMUNIDADES,  # Para el modal de edición/creación
                               comunidades_filtro=comunidades_filtro,  # Para el desplegable de filtro
                               filtros=request.args)  # Para mantener los valores seleccionados

    except Exception as err:
        flash(f"⚠️ Error al cargar clientes: {err}", "error")
        # En caso de error, devolvemos listas vacías para que no rompa el HTML
        return render_template("consultar_clientes.html", clientes=[], comunidades=LISTA_COMUNIDADES,
                               comunidades_filtro=[], filtros={})


# Funcion para añadir clientes
@app.route('/añadirCliente', methods=['GET', 'POST'])
@login_required
def añadirCliente():
    if request.method == 'POST':
        try:
            nombre_cliente = request.form.get('nombre_cliente')
            nombre_fiscal = request.form.get('nombre_fiscal')
            tamano_empresa = request.form.get('tamano_empresa')
            cif = request.form.get('cif')
            direccion = request.form.get('direccion')
            sector = request.form.get('sector')
            email_empresa = request.form.get('email_empresa')
            ca = request.form.get('CA')
            cp = request.form.get('CP')

            if not nombre_fiscal or not cif:
                raise ValidationError("El Nombre Fiscal y el CIF son obligatorios.")

            if not tamano_empresa:
                raise ValidationError("El tamaño de la empresa es obligatorio.")

            with UseDatabase(app.config['dbconfig']) as cursor:
                _SQL = """INSERT INTO clientes 
                              (nombre_cliente, nombre_fiscal, tamano_empresa, cif, direccion, sector, email_empresa,ca,cp) 
                              VALUES (%s, %s, %s, %s, %s, %s, %s,%s,%s)"""

                cursor.execute(_SQL,
                               (nombre_cliente, nombre_fiscal, tamano_empresa, cif, direccion, sector, email_empresa,
                                ca, cp))

            flash("✅ Cliente añadido con éxito.", "success")
            return redirect(url_for('consultarClientes'))

        except DuplicateError as err:
            flash(f"⛔ Error: Dato Duplicado. {err}", "error")
            return redirect(url_for('añadirCliente'))
        except ValidationError as err:
            flash(f"Error de Validación: {err}", "error")
            return redirect(url_for('añadirCliente'))
        except Exception as err:
            flash(f"⚠️ Error Desconocido: {err}", "error")
            return redirect(url_for('añadirCliente'))

    #para redirigir a la pagina donde estaba al cancelar o usar la x
    url_retorno = request.referrer #viene del html

    # si no hay origen o la pag es la misma por recarga forzamos a consulta de clientes basica
    if not url_retorno or "añadirCliente" in url_retorno:
        url_retorno = url_for('consultarClientes')

    # Pasamos 'url_retorno' a la plantilla
    return render_template("añadirCliente.html", comunidades=LISTA_COMUNIDADES, url_retorno=url_retorno)


# Editar Cliente
@app.route('/edit_client/<int:id>', methods=['POST'])
@login_required
def edit_client(id):
    #cojo lo que hay puesto
    nombre_fiscal = request.form.get('nombre_fiscal')
    nombre_cliente = request.form.get('nombre_cliente')
    cif = request.form.get('cif')
    direccion = request.form.get('direccion')
    sector = request.form.get('sector')
    email_empresa = request.form.get('email_empresa')
    tamano_empresa = request.form.get('tamano_empresa')
    ca = request.form.get('CA')
    cp = request.form.get('CP')
    fecha_alta = request.form.get('fecha_alta')

    try:
        if not nombre_fiscal or not cif:
            raise ValidationError("El Nombre Fiscal y el CIF son obligatorios.")

        with UseDatabase(app.config['dbconfig']) as cursor:
            _SQL = """
                    UPDATE clientes 
                    SET nombre_fiscal = %s,
                        nombre_cliente = %s,
                        cif = %s,
                        direccion = %s,
                        sector = %s,
                        email_empresa = %s,
                        tamano_empresa = %s,
                        ca = %s,
                        cp = %s,
                        fecha_alta = %s
                    WHERE idclientes = %s
                """
            cursor.execute(_SQL,
                           (nombre_fiscal, nombre_cliente, cif, direccion, sector, email_empresa, tamano_empresa, ca,
                            cp, fecha_alta, id))

        flash("✅ Cliente actualizado con éxito.", "success")

    except DuplicateError as err:
        flash(f"⛔ Error: Dato Duplicado. {err}", "error")
        return redirect(url_for('consultarClientes'))

    except ValidationError as err:
        flash(f"Error de Validación: {err}", "error")
        return redirect(url_for('consultarClientes'))

    except ConnectionError as err:
        flash(f"⚠️ Error de Conexión: {err}", "error")
        return redirect(url_for('consultarClientes'))

    except SQLError as err:
        flash(f"⚠️ Error SQL: {err}", "error")
        return redirect(url_for('consultarClientes'))

    except Exception as err:
        flash(f"⚠️ Error Desconocido: {err}", "error")
        return redirect(url_for('consultarClientes'))

    return redirect(url_for('consultarClientes'))


@app.route('/delete_client/<int:id>', methods=['POST'])
@login_required
def delete_client(id):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            #seteo a null la factura enlaza con esto
            _SQL_FACTURAS = """
                UPDATE facturas 
                SET idproyecto = NULL 
                WHERE idproyecto IN (SELECT idproyectos FROM proyectos WHERE idcliente = %s)
            """
            cursor.execute(_SQL_FACTURAS, (id,))

            # borro modulos asignados a los proyectos que tiene el cliente
            _SQL_MODULOS = """
                DELETE FROM proyect_modulo 
                WHERE id_proyecto IN (SELECT idproyectos FROM proyectos WHERE idcliente = %s)
            """
            cursor.execute(_SQL_MODULOS, (id,))

            #borro los proyectos
            _SQL_PROYECTOS = "DELETE FROM proyectos WHERE idcliente = %s"
            cursor.execute(_SQL_PROYECTOS, (id,))

            #finalmente borro el cliente
            _SQL_CLIENTE = "DELETE FROM clientes WHERE idclientes = %s"
            cursor.execute(_SQL_CLIENTE, (id,))

        flash("✅ Cliente eliminado. Las facturas asociadas al cliente se han desvinculado.", "success")
        return redirect(url_for('consultarClientes'))

    except ConnectionError:
        flash("⚠️ Error de Conexión: No se pudo conectar para eliminar.", "error")
        return redirect(url_for('consultarClientes'))

    except Exception as err:
        print(f"ERROR BORRAR CLIENTE: {err}")
        flash(f"Error al eliminar: {err}", "error")
        return redirect(url_for('consultarClientes'))


# ==========================================
# GESTIÓN DE PROYECTOS
# ==========================================

@app.route('/consultarProyectos/<int:id_cliente>', methods=['GET'])
@login_required
def consultarProyectos(id_cliente):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # necesario para poner el nombre del cliente en el html
            cursor.execute("SELECT nombre_fiscal FROM clientes WHERE idclientes = %s", (id_cliente,))
            cliente_data = cursor.fetchone()
            # hago un primer select donde simplemente compruebo si el cliente existe
            if not cliente_data:
                flash("⚠️ Error: El cliente no existe.", "error")
                return redirect(url_for('consultarClientes'))

            nombre_cliente = cliente_data[0]
            # saco ahora los dif values de los proyectos par el cliente
            _SQL = """
                SELECT idproyectos, tipoProyecto, estado, fecha_inicio, fecha_fin, idcliente, horas_dedicadas 
                FROM proyectos 
                WHERE idcliente = %s
            """
            cursor.execute(_SQL, (id_cliente,))
            data = cursor.fetchall()

            # lo paso a una lista para el html pq no quiere tuplas
            lista_proyectos = []
            cols = ['idproyectos', 'tipoProyecto', 'estado', 'fecha_inicio', 'fecha_fin', 'idcliente',
                    'horas_dedicadas']

            # Mapa de traducción de estados
            nombres_estados = {
                1: "Sin Empezar",
                2: "En Proceso",
                3: "Hecho"
            }

            for fila in data:
                p_dict = dict(zip(cols, fila))
                p_dict['f_inicio_str'] = p_dict['fecha_inicio'].strftime('%Y-%m-%d') if p_dict['fecha_inicio'] else ''
                p_dict['f_fin_str'] = p_dict['fecha_fin'].strftime('%Y-%m-%d') if p_dict['fecha_fin'] else ''
                if p_dict['horas_dedicadas'] is None: p_dict['horas_dedicadas'] = 0

                # Traducimos el número a texto para mostrarlo bonito
                p_dict['estado_texto'] = nombres_estados.get(p_dict['estado'], "Desconocido")

                lista_proyectos.append(p_dict)

        return render_template("consultar_proyectos.html",
                               proyectos=lista_proyectos,
                               id_cliente=id_cliente,
                               nombre_cliente=nombre_cliente)

    except Exception as err:
        flash(f"⚠️ Error al cargar proyectos: {err}", "error")
        return redirect(url_for('consultarClientes'))


@app.route('/añadirProyecto/<int:id_cliente>', methods=['GET', 'POST'])
@login_required
def añadirProyecto(id_cliente):
    if request.method == 'POST':
        try:
            tipo = request.form.get('tipoProyecto')
            estado = int(request.form.get('estado'))
            f_inicio = request.form.get('fecha_inicio')
            f_fin = request.form.get('fecha_fin')
            horas_str = request.form.get('horas_dedicadas')

            if not tipo or not f_inicio:
                raise ValidationError("El Tipo de Proyecto y la Fecha de Inicio son obligatorios.")

            # Validación de fechas para que fin no sea menor que inicio
            try:
                d_inicio = datetime.strptime(f_inicio, "%Y-%m-%d")
            except ValueError:
                raise ValidationError("Formato de fecha de inicio inválido (usa YYYY-MM-DD).")

            if not f_fin or f_fin.strip() == "":
                f_fin = None
            else:
                try:
                    d_fin = datetime.strptime(f_fin, "%Y-%m-%d")
                    if d_fin < d_inicio:
                        raise ValidationError("La fecha de finalización no puede ser menor que la fecha de inicio.")
                except ValueError:
                    raise ValidationError("Formato de fecha de finalización inválido (usa YYYY-MM-DD).")

            # gestion robusta de horas en backend
            if not horas_str or horas_str.strip() == "":
                horas_dedicadas = 0
            else:
                try:
                    horas_dedicadas = int(horas_str)
                    if horas_dedicadas < 0:
                        raise ValidationError("Las horas no pueden ser negativas.")
                except ValueError:
                    raise ValidationError("Las horas deben ser un número entero válido.")

            with UseDatabase(app.config['dbconfig']) as cursor:
                _SQL = """
                    INSERT INTO proyectos (idcliente, tipoProyecto, estado, fecha_inicio, fecha_fin, horas_dedicadas)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """
                cursor.execute(_SQL, (id_cliente, tipo, estado, f_inicio, f_fin, horas_dedicadas))

            flash("✅ Proyecto creado correctamente.", "success")
            return redirect(url_for('consultarProyectos', id_cliente=id_cliente))

        except ValidationError as err:
            flash(f"Error de Validación: {err}", "error")
        except Exception as err:
            print(f"ERROR REAL BD: {err}")
            flash(f"Error Desconocido: {err}", "error")

    return render_template("añadirProyecto.html", id_cliente=id_cliente)


@app.route('/edit_project/<int:id_proyecto>', methods=['POST'])
@login_required
def edit_project(id_proyecto):
    id_cliente = request.form.get('id_cliente_ref')
    origin = request.form.get('origin')  # origen para renderizar despues de guardar

    try:
        tipo = request.form.get('tipoProyecto')
        estado = int(request.form.get('estado'))
        f_inicio = request.form.get('fecha_inicio')
        f_fin = request.form.get('fecha_fin')
        horas_str = request.form.get('horas_dedicadas')

        # Validamos que las fechas sean lógicas antes de seguir
        if not f_inicio:
            raise ValidationError("La fecha de inicio es obligatoria.")

        try:
            d_inicio = datetime.strptime(f_inicio, "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Formato de fecha de inicio inválido.")

        if not f_fin or f_fin.strip() == "":
            f_fin = None
        else:
            try:
                d_fin = datetime.strptime(f_fin, "%Y-%m-%d")
                if d_fin < d_inicio:
                    raise ValidationError("La fecha de finalización no puede ser menor que la fecha de inicio.")
            except ValueError:
                raise ValidationError("Formato de fecha de finalización inválido.")

        # check de si horas esta vacio
        if not horas_str or horas_str.strip() == "":
            horas_dedicadas = 0

        # si es texto intentamos convertir a numero
        else:
            try:
                horas_dedicadas = int(horas_str)
                if horas_dedicadas < 0:
                    raise ValidationError("Las horas no pueden ser negativas.")
            except ValueError:
                raise ValidationError("Las horas deben ser un número entero válido.")

        with UseDatabase(app.config['dbconfig']) as cursor:
            _SQL = """
                UPDATE proyectos 
                SET tipoProyecto=%s, estado=%s, fecha_inicio=%s, fecha_fin=%s, horas_dedicadas=%s
                WHERE idproyectos=%s
            """
            cursor.execute(_SQL, (tipo, estado, f_inicio, f_fin, horas_dedicadas, id_proyecto))

        flash("✅ Proyecto actualizado.", "success")

    except Exception as err:
        flash(f"Error al editar: {err}", "error")

    # Redirección inteligente
    if origin == 'global':
        return redirect(url_for('todos_proyectos'))
    else:
        return redirect(url_for('consultarProyectos', id_cliente=id_cliente))


@app.route('/delete_project/<int:id_proyecto>', methods=['POST'])
@login_required
def delete_project(id_proyecto):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # Busco el id del proyecto y saco a que cliente pertenece, para redirigir luego
            cursor.execute("SELECT idcliente FROM proyectos WHERE idproyectos = %s", (id_proyecto,))
            row = cursor.fetchone()
            if not row:
                flash("El proyecto no existe.", "error")
                return redirect(url_for('consultarClientes'))
            id_cliente_dueno = row[0]

            # desvinculo las facturas del proyecto
            cursor.execute("UPDATE facturas SET idproyecto = NULL WHERE idproyecto = %s", (id_proyecto,))

            # borro modulos
            cursor.execute("DELETE FROM proyect_modulo WHERE id_proyecto = %s", (id_proyecto,))

            # borro proyecto
            cursor.execute("DELETE FROM proyectos WHERE idproyectos = %s", (id_proyecto,))

        flash("✅ Proyecto eliminado. Las facturas asociadas al proyecto se han desvinculado de él.", "success")
        return redirect(url_for('consultarProyectos', id_cliente=id_cliente_dueno))

    except Exception as err:
        flash(f"Error al eliminar proyecto: {err}", "error")
        return redirect(url_for('consultarClientes'))

# vista global de los proyectos
@app.route('/todos_proyectos', methods=['GET'])
@login_required
def todos_proyectos():
    try:
        # parte get
        # +defecto muestra los activos
        filtro_estado = request.args.get('estado', '1')
        filtro_empresa = request.args.get('empresa', '')
        filtro_desde = request.args.get('desde', '')
        filtro_hasta = request.args.get('hasta', '')

        with UseDatabase(app.config['dbconfig']) as cursor:
            # Consultamos con join para saber el nombre de la empresa
            #lo que hace el join es sacar los datos de la otra tabla y los junta
            _SQL = """
                SELECT p.idproyectos, p.tipoProyecto, p.estado, p.fecha_inicio, 
                       p.fecha_fin, p.idcliente, p.horas_dedicadas, c.nombre_fiscal 
                FROM proyectos p
                JOIN clientes c ON p.idcliente = c.idclientes
                WHERE 1=1
            """
            params = []

            # Aplicar filtros dinámicos
            if filtro_estado and filtro_estado != 'todos':
                _SQL += " AND p.estado = %s"
                params.append(filtro_estado)

            if filtro_empresa:
                _SQL += " AND p.idcliente = %s"
                params.append(filtro_empresa)

            if filtro_desde:
                _SQL += " AND p.fecha_inicio >= %s"
                params.append(filtro_desde)

            if filtro_hasta:
                _SQL += " AND p.fecha_inicio <= %s"
                params.append(filtro_hasta)

            _SQL += " ORDER BY p.fecha_inicio DESC"

            cursor.execute(_SQL, tuple(params))
            data = cursor.fetchall()

            # Recuperar lista de empresas para el selector del filtro
            cursor.execute("SELECT idclientes, nombre_fiscal FROM clientes ORDER BY nombre_fiscal")
            lista_empresas = cursor.fetchall()

            # Procesar resultados
            lista_proyectos = []
            cols = ['idproyectos', 'tipoProyecto', 'estado', 'fecha_inicio', 'fecha_fin', 'idcliente',
                    'horas_dedicadas', 'nombre_empresa']

            nombres_estados = {1: "Sin Empezar", 2: "En Proceso", 3: "Hecho"}

            for fila in data:
                p_dict = dict(zip(cols, fila))
                p_dict['f_inicio_str'] = p_dict['fecha_inicio'].strftime('%Y-%m-%d') if p_dict['fecha_inicio'] else ''
                p_dict['f_fin_str'] = p_dict['fecha_fin'].strftime('%Y-%m-%d') if p_dict['fecha_fin'] else ''
                if p_dict['horas_dedicadas'] is None: p_dict['horas_dedicadas'] = 0
                p_dict['estado_texto'] = nombres_estados.get(p_dict['estado'], "Desconocido")

                lista_proyectos.append(p_dict)

        return render_template("todos_proyectos.html",
                               proyectos=lista_proyectos,
                               empresas=lista_empresas,  # Para el select de filtro
                               filtros=request.args)  # Para mantener los valores en los inputs

    except Exception as err:
        flash(f"Error al cargar proyectos globales: {err}", "error")
        return redirect(url_for('home'))

# ==========================================
# GESTIÓN DE MÓDULOS DEL PROYECTO
# ==========================================

@app.route('/consultarModulos/<int:id_proyecto>', methods=['GET'])
@login_required
def consultarModulos(id_proyecto):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # saco datos del proyecto
            cursor.execute("SELECT tipoProyecto, idcliente FROM proyectos WHERE idproyectos = %s", (id_proyecto,))
            proy_data = cursor.fetchone()

            if not proy_data:
                flash("El proyecto no existe.", "error")
                return redirect(url_for('consultarClientes'))

            nombre_proyecto = proy_data[0] #saco el tipo de proyecto
            id_cliente = proy_data[1] #y el id del cliente

            # pm proyect modulo y m modulos las tablas para acortar, se hace el join para juntar los datos
            #el on con el join iguala el valor de las dos tablas para hacer el join, es decir
            # idmod es idmodulo y luego se crea una tabla con algunos regalos
            _SQL = """
                SELECT 
                    pm.id_asignacion,    
                    pm.idmod, 
                    m.modulo, 
                    pm.startDate, 
                    pm.endDate, 
                    pm.coste_variable,
                    m.description
                FROM proyect_modulo pm
                JOIN modulos m ON pm.idmod = m.id_modulo
                WHERE pm.id_proyecto = %s
            """
            cursor.execute(_SQL, (id_proyecto,))
            data = cursor.fetchall()

            lista_modulos = []
            cols = ['id_asignacion', 'idmod', 'nombre_modulo', 'inicio', 'fin', 'coste', 'descripcion']

            for fila in data:
                #esto es lo de antes como lo quiere recibir el html
                m_dict = dict(zip(cols, fila))
                #esta parte es para limpiar y que las fechas no den errores
                m_dict['inicio_str'] = m_dict['inicio'].strftime('%Y-%m-%d') if m_dict['inicio'] else ''
                m_dict['fin_str'] = m_dict['fin'].strftime('%Y-%m-%d') if m_dict['fin'] else ''
                m_dict['coste'] = float(m_dict['coste']) if m_dict['coste'] is not None else 0.0 #asegura que sea decimal
                #pone ademas 0.0 en default
                if 'descripcion' not in m_dict or m_dict['descripcion'] is None:
                    m_dict['descripcion'] = ''
                #revisa si la descripcion esta vacia, si esta pone un texto vacio, hacemos esto pq no son obligatorias
                lista_modulos.append(m_dict)

            # esta llamada es para rellenar el catalogo de los modulos generales y los ordeno alfabeticamente
            cursor.execute("SELECT id_modulo, modulo, description FROM modulos ORDER BY modulo ASC")
            catalogo_completo = cursor.fetchall()

        return render_template("consultar_modulos.html",
                               modulos=lista_modulos,
                               id_proyecto=id_proyecto,
                               nombre_proyecto=nombre_proyecto,
                               id_cliente=id_cliente,
                               catalogo_global=catalogo_completo)

    except Exception as err:
        print(f"❌ ERROR: {err}")
        flash(f"Error base de datos: {err}", "error")
        return redirect(url_for('home'))


@app.route('/anadirModuloProyecto/<int:id_proyecto>', methods=['GET', 'POST'])
@login_required
def anadirModuloProyecto(id_proyecto):
    #parte form para añadir
    if request.method == 'POST':
        try:
            id_modulo_catalogo = request.form.get('idmod')
            start_date = request.form.get('startDate')
            end_date = request.form.get('endDate')
            coste = request.form.get('coste_variable')

            if not id_modulo_catalogo or not start_date:
                raise ValidationError("Faltan datos obligatorios.")

            # Comprobación de fechas lógica compruebo formato, asigno end date si vacio y luego miro menor y mayor que
            try:
                d_start = datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                raise ValidationError("Formato de fecha de inicio incorrecto.")

            if not end_date or end_date.strip() == "":
                end_date = None
            else:
                try:
                    d_end = datetime.strptime(end_date, "%Y-%m-%d")
                    if d_end < d_start:
                        raise ValidationError("La fecha de finalización no puede ser menor que la fecha de inicio.")
                except ValueError:
                    raise ValidationError("Formato de fecha de fin incorrecto.")

            if not coste: coste = 0

            with UseDatabase(app.config['dbconfig']) as cursor:
                _SQL = """
                    INSERT INTO `proyect_modulo` 
                    (`id_proyecto`, `idmod`, `startDate`, `endDate`, `coste_variable`)
                    VALUES (%s, %s, %s, %s, %s)
                """
                cursor.execute(_SQL, (id_proyecto, id_modulo_catalogo, start_date, end_date, coste))

            flash("✅ Módulo asignado correctamente.", "success")
            # vuelves para ver el modulo
            return redirect(url_for('consultarModulos', id_proyecto=id_proyecto))

        except Exception as err:
            print(f"❌ ERROR INSERTAR: {err}")
            flash(f"Error: {err}", "error")
            return redirect(url_for('consultarModulos', id_proyecto=id_proyecto))
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # Cargamos el catálogo general para el desplegable
            cursor.execute("SELECT `id_modulo`, `modulo` FROM `modulos` ORDER BY `modulo`")
            catalogo_modulos = cursor.fetchall()

            # Sacamos el id_cliente para el botón de "volver"
            cursor.execute("SELECT `idcliente` FROM `proyectos` WHERE `idproyectos`=%s", (id_proyecto,))
            row = cursor.fetchone()
            id_cliente = row[0] if row else 0 #wi no lo pone como 0 para evitar fallo

        return render_template("anadirModulo.html",
                               id_proyecto=id_proyecto,
                               catalogo=catalogo_modulos,
                               id_cliente=id_cliente)

    except Exception as err:
        flash(f"Error al cargar formulario: {err}", "error")
        return redirect(url_for('consultarModulos', id_proyecto=id_proyecto))

@app.route('/crearModuloGeneral/<int:id_proyecto_retorno>', methods=['POST'])
@login_required
def crearModuloGeneral(id_proyecto_retorno):
    try:
        nombre_nuevo_modulo = request.form.get('nombre_modulo_nuevo')
        descripcion_nueva = request.form.get('descripcion_nueva')

        if not nombre_nuevo_modulo:
            flash("El nombre del módulo es obligatorio.", "error")
            return redirect(url_for('anadirModuloProyecto', id_proyecto=id_proyecto_retorno))

        with UseDatabase(app.config['dbconfig']) as cursor:
            #insertar el modulo general
            _SQL = "INSERT INTO modulos (modulo, description) VALUES (%s, %s)"
            cursor.execute(_SQL, (nombre_nuevo_modulo, descripcion_nueva))

        flash(f"✅ Módulo '{nombre_nuevo_modulo}' creado en el catálogo.", "success")

    except DuplicateError:
        flash("⚠️ Ese nombre de módulo ya existe en el catálogo.", "error")
    except Exception as err:
        flash(f"Error al crear módulo: {err}", "error")

    return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))


@app.route('/editarCatalogoModulo/<int:id_modulo>', methods=['POST'])
@login_required
def editarCatalogoModulo(id_modulo):
    # Necesitamos el ID del proyecto para volver a la página correcta
    id_proyecto_retorno = request.form.get('id_proyecto_ref')

    try:
        nuevo_nombre = request.form.get('nombre_modulo')
        nueva_desc = request.form.get('descripcion')

        if not nuevo_nombre:
            flash("El nombre del módulo no puede estar vacío.", "error")
            return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))

        with UseDatabase(app.config['dbconfig']) as cursor:
            # actualizo la tabla de los modulos
            _SQL = "UPDATE modulos SET modulo = %s, description = %s WHERE id_modulo = %s"
            cursor.execute(_SQL, (nuevo_nombre, nueva_desc, id_modulo))

        flash("✅ Datos del módulo actualizados en el catálogo general.", "success")

    except Exception as err:
        flash(f"Error al editar catálogo: {err}", "error")

    return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))


# aqui edito el modulo de un proyecto concreto
@app.route('/editarModuloProyecto/<int:id_asignacion>', methods=['POST'])
@login_required
def editarModuloProyecto(id_asignacion):
    # recupero el id para redirigir
    # Lo sacamos del formulario antes de validar nada.
    # Así, si fallan las fechas, sabemos a qué proyecto volver.
    id_proyecto_retorno = request.form.get('id_proyecto_ref')

    try:
        start_date = request.form.get('startDate')
        end_date = request.form.get('endDate')
        coste = request.form.get('coste_variable')

        # Comprobación de fechas lógica
        if start_date:
            try:
                d_start = datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                raise ValidationError("Fecha de inicio inválida.")

            if not end_date or end_date.strip() == "":
                end_date = None
            else:
                try:
                    d_end = datetime.strptime(end_date, "%Y-%m-%d")
                    #comprobacion de menor que
                    if d_end < d_start:
                        raise ValidationError("La fecha de finalización no puede ser menor que la fecha de inicio.")
                except ValueError:
                    raise ValidationError("Fecha de fin inválida.")
        else:
            if not end_date: end_date = None

        if not coste: coste = 0

        with UseDatabase(app.config['dbconfig']) as cursor:
            # saco el id proyecto para luego redirigir
            cursor.execute("SELECT id_proyecto FROM proyect_modulo WHERE id_asignacion=%s", (id_asignacion,))
            row = cursor.fetchone()

            #evito proyecto 0
            if not row:
                flash("⚠️ Error: Esa asignación no existe.", "error")
                return redirect(url_for('home'))

            # Actualizamos con el ID real de la base de datos (más seguro que el del form)
            id_proyecto_retorno = row[0]

            # actualizo el proyecto
            _SQL = """
                UPDATE `proyect_modulo` 
                SET `startDate`=%s, `endDate`=%s, `coste_variable`=%s
                WHERE `id_asignacion`=%s
            """
            cursor.execute(_SQL, (start_date, end_date, coste, id_asignacion))

        flash("✅ Asignación actualizada.", "success")
        return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))

    # CAPTURA DE ERRORES DE VALIDACIÓN (Fechas mal, etc)
    except ValidationError as err:
        flash(f"Error de validación: {err}", "error")
        # Usamos el ID que recuperamos al principio del formulario hidden
        if id_proyecto_retorno:
            return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))
        else:
            return redirect(url_for('home'))

    except Exception as err:
        flash(f"Error: {err}", "error")
        if id_proyecto_retorno:
            return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))
        else:
            return redirect(url_for('home'))

# eliminacion de modulo normal
@app.route('/eliminarModuloProyecto/<int:id_asignacion>', methods=['POST'])
@login_required
def eliminarModuloProyecto(id_asignacion):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # saco el id_proyecto antes de borrar por si redirijo
            cursor.execute("SELECT id_proyecto FROM proyect_modulo WHERE id_asignacion=%s", (id_asignacion,))
            row = cursor.fetchone()

            # CHECK DE SEGURIDAD: Si no existe, cortamos aquí para no redirigir al proyecto 0
            if not row:
                flash("⚠️ Error: Esa asignación no existe o ya fue borrada.", "error")
                return redirect(url_for('home'))  # O a consultarClientes

            # Si existe, cogemos el ID real
            id_proyecto = row[0]

            cursor.execute("DELETE FROM `proyect_modulo` WHERE `id_asignacion`=%s", (id_asignacion,))

        flash("✅ Módulo desvinculado.", "success")
        return redirect(url_for('consultarModulos', id_proyecto=id_proyecto))

    except Exception as err:
        flash(f"Error: {err}", "error")
        return redirect(url_for('home'))


# esta elimina todos los modulos que estan generales, por ej si tengo creado chat bot de forma general
#elimino todos los modulos linkeados a este
@app.route('/eliminarModuloGlobal/<int:id_modulo>', methods=['POST'])
@login_required
def eliminarModuloGlobal(id_modulo):
    # Sacamos a que proyecto volver al borrar
    id_proyecto_retorno = request.form.get('id_proyecto_ref')

    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # borra todas las veces que este modulo se usa en cualquier proyecto
            _SQL_DELETE_LINKS = "DELETE FROM proyect_modulo WHERE idmod = %s"
            cursor.execute(_SQL_DELETE_LINKS, (id_modulo,))

            # luego lo borramos del catalogo general
            _SQL_DELETE_CATALOG = "DELETE FROM modulos WHERE id_modulo = %s"
            cursor.execute(_SQL_DELETE_CATALOG, (id_modulo,))

        flash("✅ Módulo eliminado del sistema y desvinculado de todos los proyectos.", "success")

    except Exception as err:
        print(f"ERROR BORRADO GLOBAL: {err}")
        flash(f"Error al eliminar del catálogo: {err}", "error")

    # Si veníamos de un proyecto, volvemos a él. Si no, al home.
    if id_proyecto_retorno:
        return redirect(url_for('consultarModulos', id_proyecto=id_proyecto_retorno))
    else:
        return redirect(url_for('home'))


# ==========================================
# GESTIÓN DE FACTURAS
# ==========================================

@app.route('/consultarFacturas', methods=['GET'])
@login_required
def consultarFacturas():
    try:
        filtro_tipo = request.args.get('tipo', '')
        filtro_empresa = request.args.get('empresa', '')
        filtro_desde = request.args.get('desde', '')
        filtro_hasta = request.args.get('hasta', '')

        with UseDatabase(app.config['dbconfig']) as cursor:
            _SQL = """
                SELECT 
                    f.idfacturas, f.tipo, f.num_refFactura, f.concepto_Fact, 
                    f.precio_total, f.fecha_emision, f.archivo_pdf,
                    p.tipoProyecto, c.nombre_fiscal, c.idclientes
                FROM facturas f
                LEFT JOIN proyectos p ON f.idproyecto = p.idproyectos
                LEFT JOIN clientes c ON p.idcliente = c.idclientes
                WHERE 1=1
            """
            params = []

            if filtro_tipo:
                _SQL += " AND f.tipo = %s"
                params.append(filtro_tipo)
            if filtro_empresa:
                _SQL += " AND c.idclientes = %s"
                params.append(filtro_empresa)
            if filtro_desde:
                _SQL += " AND f.fecha_emision >= %s"
                params.append(filtro_desde)
            if filtro_hasta:
                _SQL += " AND f.fecha_emision <= %s"
                params.append(filtro_hasta)

            _SQL += " ORDER BY f.fecha_emision DESC"

            cursor.execute(_SQL, tuple(params))
            data = cursor.fetchall()

            lista_facturas = []
            cols = ['id', 'tipo', 'ref', 'concepto', 'precio', 'fecha', 'pdf', 'proyecto', 'cliente', 'id_cliente']

            total_ingresos = 0
            total_gastos = 0

            for fila in data:
                f_dict = dict(zip(cols, fila))
                f_dict['fecha_str'] = f_dict['fecha'].strftime('%Y-%m-%d') if f_dict['fecha'] else ''
                val = float(f_dict['precio']) if f_dict['precio'] else 0.0
                if f_dict['tipo'] == 1:
                    total_ingresos += val
                else:
                    total_gastos += val
                lista_facturas.append(f_dict)

            cursor.execute("SELECT idclientes, nombre_fiscal FROM clientes ORDER BY nombre_fiscal")
            lista_empresas = cursor.fetchall()

            # Añadimos consulta de proyectos para el modal de editar
            _SQL_PROY = """
                SELECT p.idproyectos, p.tipoProyecto, c.nombre_fiscal 
                FROM proyectos p
                JOIN clientes c ON p.idcliente = c.idclientes
                ORDER BY c.nombre_fiscal, p.tipoProyecto
            """
            cursor.execute(_SQL_PROY)
            lista_proyectos = cursor.fetchall()

        return render_template("consultar_facturas.html",
                               facturas=lista_facturas,
                               empresas=lista_empresas,
                               proyectos=lista_proyectos,
                               totales={'ingresos': total_ingresos, 'gastos': total_gastos,
                                        'balance': total_ingresos - total_gastos},
                               filtros=request.args)

    except Exception as err:
        print(f"ERROR EN CONSULTAR FACTURAS: {err}") # Imprime el error real
        flash(f"Error al cargar facturas: {err}", "error")
        return redirect(url_for('home'))


@app.route('/anadirFactura', methods=['GET', 'POST'])
@login_required
def anadirFactura():
    if request.method == 'POST':
        try:
            tipo = request.form.get('tipo')
            num_ref = request.form.get('num_refFactura')
            concepto = request.form.get('concepto_Fact')
            precio = request.form.get('precio_total')
            fecha = request.form.get('fecha_emision')
            id_proyecto = request.form.get('idproyecto')

            if not num_ref or not precio or not fecha:
                raise ValidationError("Referencia, Precio y Fecha son obligatorios.")

            archivo_pdf = request.files.get('archivo_pdf')
            nombre_archivo = None

            if archivo_pdf and archivo_pdf.filename != '':
                if allowed_file(archivo_pdf.filename):
                    filename = secure_filename(archivo_pdf.filename)
                    nombre_archivo = f"{int(time.time())}_{filename}"
                    archivo_pdf.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo))
                else:
                    raise ValidationError("Formato de archivo no permitido.")

            if not id_proyecto or id_proyecto == "":
                id_proyecto = None

            with UseDatabase(app.config['dbconfig']) as cursor:
                _SQL = """INSERT INTO facturas (idproyecto, tipo, num_refFactura, concepto_Fact, precio_total, fecha_emision, archivo_pdf) 
                          VALUES (%s, %s, %s, %s, %s, %s, %s)"""
                cursor.execute(_SQL, (id_proyecto, tipo, num_ref, concepto, precio, fecha, nombre_archivo))

            flash("✅ Factura registrada correctamente.", "success")
            return redirect(url_for('consultarFacturas'))

        except Exception as err:
            flash(f"Error: {err}", "error")

    # GET para el formulario
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            _SQL_PROY = """
                    SELECT p.idproyectos, p.tipoProyecto, c.nombre_fiscal 
                    FROM proyectos p
                    JOIN clientes c ON p.idcliente = c.idclientes
                    ORDER BY c.nombre_fiscal, p.tipoProyecto
                """
            cursor.execute(_SQL_PROY)
            lista_proyectos = cursor.fetchall()

        # AQUÍ SE PASA LA LISTA A LA PLANTILLA
        return render_template("anadir_factura.html", proyectos=lista_proyectos)

    except Exception as err:
        flash(f"Error al cargar formulario: {err}", "error")
        return redirect(url_for('home'))


@app.route('/editarFactura/<int:id>', methods=['POST'])  # <--- Solo POST
@login_required
def editarFactura(id):
    try:
        tipo = request.form.get('tipo')
        num_ref = request.form.get('num_refFactura')
        concepto = request.form.get('concepto_Fact')
        precio = request.form.get('precio_total')
        fecha = request.form.get('fecha_emision')
        id_proyecto = request.form.get('idproyecto')

        if not id_proyecto or id_proyecto == "":
            id_proyecto = None

        archivo_pdf = request.files.get('archivo_pdf')

        with UseDatabase(app.config['dbconfig']) as cursor:
            # si se sube uno nuevo, reemplazamos
            if archivo_pdf and archivo_pdf.filename != '':
                if allowed_file(archivo_pdf.filename):
                    # Podria borrar viejo en un futuro...

                    filename = secure_filename(archivo_pdf.filename)
                    nombre_archivo = f"{int(time.time())}_{filename}"
                    archivo_pdf.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo))

                    _SQL = """UPDATE facturas SET tipo=%s, num_refFactura=%s, concepto_Fact=%s, precio_total=%s, fecha_emision=%s, idproyecto=%s, archivo_pdf=%s WHERE idfacturas=%s"""
                    cursor.execute(_SQL, (tipo, num_ref, concepto, precio, fecha, id_proyecto, nombre_archivo, id))
                else:
                    raise ValidationError("Formato PDF no válido")
            else:
                # Si no suben PDF, solo actualizamos datos
                _SQL = """UPDATE facturas SET tipo=%s, num_refFactura=%s, concepto_Fact=%s, precio_total=%s, fecha_emision=%s, idproyecto=%s WHERE idfacturas=%s"""
                cursor.execute(_SQL, (tipo, num_ref, concepto, precio, fecha, id_proyecto, id))

        flash("✅ Factura actualizada correctamente.", "success")

    except Exception as err:
        flash(f"Error al editar: {err}", "error")

    # Al terminar, volvemos a la misma lista
    return redirect(url_for('consultarFacturas'))

@app.route('/eliminarFactura/<int:id>', methods=['POST'])
@login_required
def eliminarFactura(id):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # Primero obtengo el nombre del archivo para borrarlo
            cursor.execute("SELECT archivo_pdf FROM facturas WHERE idfacturas = %s", (id,))
            row = cursor.fetchone()

            # Borrar de la base de datos
            cursor.execute("DELETE FROM facturas WHERE idfacturas = %s", (id,))

            # Si se borró de la BD exitosamente, borramos el archivo físico
            if row and row[0]:
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], row[0])
                if os.path.exists(file_path):
                    os.remove(file_path)

        flash("✅ Factura eliminada correctamente.", "success")
    except Exception as err:
        flash(f"Error al eliminar: {err}", "error")

    return redirect(url_for('consultarFacturas'))


# ==========================================
#  SISTEMA FACTURACIÓN N8N (PÁGINA INDEPENDIENTE)
# ==========================================

# obtener los proyectos de un cliente json
@app.route('/api/get_proyectos/<int:id_cliente>')
@login_required
def api_get_proyectos(id_cliente):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            cursor.execute("SELECT idproyectos, tipoProyecto FROM proyectos WHERE idcliente = %s",
                           (id_cliente,))
            data = cursor.fetchall()
            #devuelvo en json y se envia
            return jsonify([{'id': row[0], 'nombre': row[1]} for row in data])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# obtener modulos json
@app.route('/api/get_modulos/<int:id_proyecto>')
@login_required
def api_get_modulos(id_proyecto):
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # JOIN para sacar el nombre del módulo y el precio asignado
            _SQL = """
                SELECT pm.id_asignacion, m.modulo, pm.coste_variable 
                FROM proyect_modulo pm
                JOIN modulos m ON pm.idmod = m.id_modulo
                WHERE pm.id_proyecto = %s
            """
            cursor.execute(_SQL, (id_proyecto,))
            data = cursor.fetchall()

            modulos = []
            for row in data:
                modulos.append({
                    'id': row[0],
                    'nombre': row[1],
                    'precio': float(row[2]) if row[2] else 0.0
                })
            return jsonify(modulos)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# para crear nueva fact
@app.route('/nuevaFacturaN8N', methods=['GET'])
@login_required
def nuevaFacturaN8N():
    try:
        with UseDatabase(app.config['dbconfig']) as cursor:
            # Solo necesitamos la lista de empresas para empezar
            cursor.execute("SELECT idclientes, nombre_fiscal FROM clientes ORDER BY nombre_fiscal")
            empresas = cursor.fetchall()
        return render_template("nueva_factura_n8n.html", empresas=empresas)
    except Exception as e:
        flash(f"Error al cargar formulario: {e}", "error")
        return redirect(url_for('consultarFacturas'))


# 4. enviar, recibir y mostrar preview
@app.route('/enviarFacturaN8N', methods=['POST'])
@login_required
def enviarFacturaN8N():
    # URL de tu webhook de n8n
    N8N_WEBHOOK_URL = "https://n8n-core-production-u62757.vm.elestio.app/webhook/3d9ecabb-ba26-4f4e-8804-82a30655e93e"

    try:
        id_proyecto = request.form.get('id_proyecto')
        ids_modulos = request.form.getlist('modulos_check')

        if not id_proyecto or not ids_modulos:
            flash("⚠️ Debes seleccionar proyecto y módulos.", "error")
            return redirect(url_for('nuevaFacturaN8N'))

        with UseDatabase(app.config['dbconfig']) as cursor:
            # Datos Cliente
            cursor.execute("""
                SELECT c.nombre_fiscal, c.cif, c.direccion, c.email_empresa, p.tipoProyecto
                FROM proyectos p JOIN clientes c ON p.idcliente = c.idclientes
                WHERE p.idproyectos = %s
            """, (id_proyecto,))
            datos_cli = cursor.fetchone()

            # Datos Módulos
            format_strings = ','.join(['%s'] * len(ids_modulos))
            cursor.execute(f"""
                SELECT m.modulo, m.description, pm.coste_variable
                FROM proyect_modulo pm JOIN modulos m ON pm.idmod = m.id_modulo
                WHERE pm.id_asignacion IN ({format_strings})
            """, tuple(ids_modulos))
            items_data = cursor.fetchall()

        # Construir JSON
        lista_items = []
        total = 0.0
        for item in items_data:
            coste = float(item[2]) if item[2] else 0.0
            lista_items.append({"concepto": item[0], "descripcion": item[1], "precio": coste})
            total += coste

        # Referencia temporal
        ref_factura = f"AUTO-{int(time.time())}"
        fecha_hoy = datetime.now().strftime("%Y-%m-%d")

        payload = {
            "fecha": fecha_hoy,
            "ref_interna": ref_factura,
            "cliente": {
                "nombre": datos_cli[0], "cif": datos_cli[1],
                "direccion": datos_cli[2], "email": datos_cli[3]
            },
            "proyecto": datos_cli[4],
            "items": lista_items,
            "total": total
        }

        # Enviar a n8n
        import requests
        response = requests.post(N8N_WEBHOOK_URL, json=payload)

        if response.status_code == 200:
            # --- GUARDAR EN TEMP ---
            nombre_archivo_temp = f"TEMP_{ref_factura}.pdf"
            ruta_temp = os.path.join(app.config['TEMP_FOLDER'], nombre_archivo_temp)

            with open(ruta_temp, 'wb') as f:
                f.write(response.content)

            # --- RENDERIZAR VISTA PREVIA ---
            # Pasamos todos los datos necesarios para guardar después
            datos_previsualizacion = {
                'id_proyecto': id_proyecto,
                'ref': ref_factura,
                'fecha': fecha_hoy,
                'total': total,
                'archivo_temp': nombre_archivo_temp,
                'cliente': datos_cli[0]
            }

            return render_template("preview_factura_n8n.html", datos=datos_previsualizacion)

        else:
            flash(f"⚠️ Error n8n: {response.text}", "error")
            return redirect(url_for('nuevaFacturaN8N'))

    except Exception as e:
        print(f"ERROR N8N: {e}")
        flash(f"Error procesando solicitud: {e}", "error")
        return redirect(url_for('consultarFacturas'))


# confirmo la factura
@app.route('/confirmarFacturaN8N', methods=['POST'])
@login_required
def confirmarFacturaN8N():
    try:
        # Recogemos los datos ocultos del formulario de preview
        id_proyecto = request.form.get('id_proyecto')
        archivo_temp = request.form.get('archivo_temp')
        ref = request.form.get('ref')
        fecha = request.form.get('fecha')
        total = request.form.get('total')

        # Rutas
        ruta_origen = os.path.join(app.config['TEMP_FOLDER'], archivo_temp)

        # Nombre final limpio
        nombre_final = f"FACTURA_{ref}.pdf"
        ruta_destino = os.path.join(app.config['UPLOAD_FOLDER'], nombre_final)

        # muevo de temp a final
        if os.path.exists(ruta_origen):
            shutil.move(ruta_origen, ruta_destino)
        else:
            raise Exception("El archivo temporal ha expirado o no existe.")

        # inserto en la base de datos
        with UseDatabase(app.config['dbconfig']) as cursor:
            _SQL_INSERT = """
                INSERT INTO facturas 
                (idproyecto, tipo, num_refFactura, concepto_Fact, precio_total, fecha_emision, archivo_pdf) 
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(_SQL_INSERT, (
                id_proyecto,
                1,  # Tipo 1 = Ingreso
                ref,
                "Factura Automática (N8N)",
                total,
                fecha,
                nombre_final
            ))

        flash("✅ Factura confirmada y guardada correctamente.", "success")
        return redirect(url_for('consultarFacturas'))

    except Exception as e:
        flash(f"Error al confirmar: {e}", "error")
        return redirect(url_for('consultarFacturas'))


# si quiero descartar
@app.route('/descartarFacturaN8N', methods=['POST'])
@login_required
def descartarFacturaN8N():
    try:
        archivo_temp = request.form.get('archivo_temp')
        if archivo_temp:
            ruta_temp = os.path.join(app.config['TEMP_FOLDER'], archivo_temp)
            if os.path.exists(ruta_temp):
                os.remove(ruta_temp)  # Borramos el archivo físico

        flash("🗑️ Factura descartada. No se ha guardado nada.", "info")
        return redirect(url_for('consultarFacturas'))  # Volvemos al generador

    except Exception as e:
        print(f"Error borrando temp: {e}")
        return redirect(url_for('consultarFacturas'))

@app.route('/')
def index():
    return redirect(url_for("login"))

@app.route("/home")
@login_required
def home():
    return render_template("home.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)