import json
from datetime import date, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import (
    DAYS, MODULES, MODULE_TIMES, INTEREST_OPTIONS, CAMPUS_PLACES,
    format_slot_label, Course, Profile, UserCourse, StudyGroup,
    StudySession, Review, SwipeAction
)

SUGGESTED_COURSES = [
    'Cálculo Diferencial',
    'Taller de Física I',
    'Programación',
    'Estadística',
    'Taller de Métodos de Innovación Ágiles',
    'Base de Datos',
    'Álgebra',
]

DAY_INDEX = {code: idx for idx, (code, _) in enumerate(DAYS)}
MOD_INDEX = {code: idx for idx, (code, _) in enumerate(MODULES)}
MONTH_SHORT = ['', 'ENE', 'FEB', 'MAR', 'ABR', 'MAY', 'JUN', 'JUL', 'AGO', 'SEP', 'OCT', 'NOV', 'DIC']


def slot_sort_key(slot_code):
    try:
        d, m = slot_code.split('-')
        return (DAY_INDEX.get(d, 99), MOD_INDEX.get(m, 99))
    except ValueError:
        return (99, 99)


def next_date_for_day(day_code):
    today = date.today()
    target_wd = DAY_INDEX.get(day_code, 0)
    delta = (target_wd - today.weekday()) % 7
    return today + timedelta(days=delta)


def compute_group_score(my_slots, other_slots, my_interests, other_interests):
    overlap = sorted(list(set(my_slots) & set(other_slots)), key=slot_sort_key)
    n = len(overlap)
    if n >= 3:
        time_pts = 60
    elif n == 2:
        time_pts = 50
    elif n == 1:
        time_pts = 38
    else:
        time_pts = 0

    my_set = set(my_interests or [])
    other_set = set(other_interests or [])
    common_interests = sorted(list(my_set & other_set))
    if my_set and other_set:
        interest_pts = round(40 * len(common_interests) / max(1, len(my_set)))
    else:
        interest_pts = 20

    score = min(99, time_pts + interest_pts) if n > 0 else min(35, interest_pts)
    return score, overlap, common_interests


def compute_tutor_score(my_slots, tutor_slots, avg_rating, my_interests, tutor_interests):
    overlap = sorted(list(set(my_slots) & set(tutor_slots)), key=slot_sort_key)
    n = len(overlap)
    if n >= 3:
        time_pts = 45
    elif n == 2:
        time_pts = 38
    elif n == 1:
        time_pts = 28
    else:
        time_pts = 0

    effective_rating = avg_rating if avg_rating > 0 else 4.5
    rating_pts = round((effective_rating / 5.0) * 35)

    my_set = set(my_interests or [])
    tutor_set = set(tutor_interests or [])
    common_interests = sorted(list(my_set & tutor_set))
    if my_set and tutor_set:
        interest_pts = round(20 * len(common_interests) / max(1, len(my_set)))
    else:
        interest_pts = 12

    score = min(99, time_pts + rating_pts + interest_pts) if n > 0 else min(45, rating_pts)
    return score, overlap, common_interests


def ensure_demo_data():
    """Carga ramos, cuenta demo, compañeros, grupos, tutores con reseñas reales y sesiones iniciales."""
    courses = {}
    for name in SUGGESTED_COURSES:
        c, _ = Course.objects.get_or_create(name=name)
        courses[name] = c

    if User.objects.filter(username='ana.demo@udd.cl').exists():
        seed_extra_community(courses)
        return
def seed_extra_community(courses):
    """Agrega 22 usuarios (13 estudiantes + 9 tutores), reseñas y 8 grupos abiertos sin borrar datos previos."""
    if User.objects.filter(username='valentina.castro@udd.cl').exists():
        return

    extra_students = [
        ('valentina.castro@udd.cl', 'Valentina Castro', 'Ingeniería Civil Informática', '2do año', 'Presencial',
         'Prefiero avanzar con ejercicios tipo certamen en biblioteca.',
         ['Preparar certamen', 'Resolver guías'],
         ['Lun-H5', 'Mar-H5', 'Jue-H5', 'Vie-H3', 'Sab-H2'], '#0B4AA2',
         ['Cálculo Diferencial', 'Programación']),

        ('tomas.herrera@udd.cl', 'Tomás Herrera', 'Ingeniería Civil Industrial', '2do año', 'Ambos',
         'Busco equipo constante para no estudiar a última hora antes de los controles.',
         ['Preparar certamen', 'Trabajo en equipo'],
         ['Lun-H6', 'Mar-H4', 'Mar-H6', 'Jue-H6', 'Sab-H3'], '#1D4ED8',
         ['Cálculo Diferencial', 'Taller de Física I']),

        ('catalina.fuentes@udd.cl', 'Catalina Fuentes', 'Ingeniería Civil Informática', '3er año', 'Online',
         'Me gusta ordenar apuntes en conjunto y repasar consultas SQL.',
         ['Explicación práctica', 'Trabajo en equipo'],
         ['Lun-H5', 'Mie-H5', 'Jue-H5', 'Vie-H3'], '#0369A1',
         ['Base de Datos', 'Taller de Métodos de Innovación Ágiles']),

        ('benjamin.riquelme@udd.cl', 'Benjamín Riquelme', 'Ingeniería Civil Plan Común', '1er año', 'Presencial',
         'Recién entrando a cálculo y física, apañador para hacer guías completas.',
         ['Partir desde cero', 'Resolver guías'],
         ['Lun-H5', 'Mar-H5', 'Mie-H4', 'Jue-H6', 'Sab-H2'], '#2563EB',
         ['Cálculo Diferencial', 'Taller de Física I', 'Álgebra']),

        ('antonia.navarro@udd.cl', 'Antonia Navarro', 'Ingeniería Comercial', '2do año', 'Ambos',
         'Necesito repasar probabilidades y optimización con alguien ordenado.',
         ['Preparar certamen', 'Estudio silencioso'],
         ['Mar-H4', 'Mar-H5', 'Jue-H5', 'Vie-H3'], '#1E40AF',
         ['Estadística', 'Cálculo Diferencial']),

        ('vicente.munoz@udd.cl', 'Vicente Muñoz', 'Ingeniería Civil Informática', '2do año', 'Presencial',
         'Apañando para debuggear laboratorios y hacer ejercicios de cinemática.',
         ['Explicación práctica', 'Resolver guías'],
         ['Lun-H6', 'Mar-H6', 'Jue-H6', 'Sab-H2', 'Sab-H3'], '#0284C7',
         ['Programación', 'Taller de Física I']),

        ('francisca.morales@udd.cl', 'Francisca Morales', 'Ingeniería Civil Industrial', '3er año', 'Ambos',
         'Estudio con bloques Pomodoro de 50 min, cero distracciones.',
         ['Estudio silencioso', 'Preparar certamen'],
         ['Lun-H5', 'Mar-H5', 'Jue-H5', 'Vie-H4'], '#0B4AA2',
         ['Estadística', 'Taller de Métodos de Innovación Ágiles']),

        ('cristobal.diaz@udd.cl', 'Cristóbal Díaz', 'Ingeniería Civil Informática', '2do año', 'Online',
         'Busco dupla para practicar Python, SQL y repasar derivadas.',
         ['Resolver guías', 'Explicación práctica'],
         ['Lun-H6', 'Mar-H5', 'Jue-H6', 'Sab-H3'], '#1D4ED8',
         ['Cálculo Diferencial', 'Programación', 'Base de Datos']),

        ('javiera.campos@udd.cl', 'Javiera Campos', 'Ingeniería Civil Plan Común', '1er año', 'Presencial',
         'Me sirve mucho explicar en voz alta en pizarra para fijar la materia.',
         ['Trabajo en equipo', 'Partir desde cero'],
         ['Mar-H4', 'Mie-H3', 'Jue-H5', 'Sab-H2'], '#0369A1',
         ['Álgebra', 'Taller de Física I']),

        ('martin.salazar@udd.cl', 'Martín Salazar', 'Ingeniería Civil Industrial', '2do año', 'Presencial',
         'Tengo varias guías resueltas de semestres pasados para compartir.',
         ['Preparar certamen', 'Resolver guías'],
         ['Lun-H5', 'Mar-H6', 'Jue-H5', 'Vie-H3'], '#2563EB',
         ['Cálculo Diferencial', 'Estadística']),

        ('isidora.bravo@udd.cl', 'Isidora Bravo', 'Ingeniería Civil Informática', '3er año', 'Ambos',
         'Organizada con horarios, busco gente puntual para proyectos y pruebas.',
         ['Trabajo en equipo', 'Explicación práctica'],
         ['Lun-H6', 'Mar-H5', 'Jue-H6', 'Vie-H3', 'Sab-H3'], '#1E3A8A',
         ['Programación', 'Base de Datos', 'Taller de Métodos de Innovación Ágiles']),

        ('joaquin.vega@udd.cl', 'Joaquín Vega', 'Ingeniería Civil Plan Común', '1er año', 'Presencial',
         'Quiero subir notas en el segundo certamen de cálculo y física.',
         ['Preparar certamen', 'Partir desde cero'],
         ['Lun-H5', 'Mar-H4', 'Mar-H5', 'Jue-H6', 'Sab-H2'], '#0284C7',
         ['Cálculo Diferencial', 'Taller de Física I', 'Álgebra']),

        ('emilia.cardenas@udd.cl', 'Emilia Cárdenas', 'Ingeniería Civil Industrial', '2do año', 'Online',
         'Disponible después de almuerzo y sábados en la mañana para repasar.',
         ['Resolver guías', 'Estudio silencioso'],
         ['Mar-H5', 'Jue-H5', 'Vie-H3', 'Sab-H2', 'Sab-H3'], '#0B4AA2',
         ['Taller de Física I', 'Estadística']),
    ]

    created_students = []
    for email, name, career, yr, mod, bio, interests, slots, color, c_names in extra_students:
        if User.objects.filter(username=email).exists():
            continue
        u = User.objects.create_user(email, email, 'demo1234', first_name=name)
        p = Profile.objects.create(
            user=u, full_name=name, career=career, year_label=yr, modality=mod,
            bio=bio, primary_role='estudiante', interests=interests,
            availability_slots=slots, avatar_color=color, onboarding_completed=True,
        )
        for cn in c_names:
            if cn in courses:
                UserCourse.objects.get_or_create(profile=p, course=courses[cn], defaults={'role': 'estudiante'})
        created_students.append(p)

    extra_tutors = [
        ('ignacio.valenzuela@udd.cl', 'Ignacio Valenzuela', 'Ingeniería Civil Informática', '4to año', 'Ambos', 11000,
         'Ayudante de Cálculo Diferencial y Álgebra hace 2 años.',
         'Vamos directo a los ejercicios que entran en certamen con pauta paso a paso.',
         ['Preparar certamen', 'Resolver guías'],
         ['Lun-H5', 'Mar-H5', 'Jue-H5', 'Sab-H2'], '#0F766E',
         ['Cálculo Diferencial', 'Álgebra'],
         [(5, 'Clarísimo para explicar límites y derivadas implícitas.'), (5, 'Súper puntual y trae material propio.')]),

        ('constanza.silva@udd.cl', 'Constanza Silva', 'Ingeniería Civil Industrial', '5to año', 'Presencial', 15000,
         'Ex ayudante coordinadora de Taller de Física I y Cálculo.',
         'Metodología visual para diagramas de cuerpo libre, energía y optimización.',
         ['Explicación práctica', 'Preparar certamen'],
         ['Lun-H6', 'Mar-H4', 'Mar-H6', 'Jue-H6'], '#047857',
         ['Taller de Física I', 'Cálculo Diferencial'],
         [(5, 'Me salvó el ramo literalmente, 10/10.'), (5, 'Explica mejor que en cátedra.')]),

        ('felipe.araya@udd.cl', 'Felipe Araya', 'Ingeniería Civil Informática', '4to año', 'Online', 10000,
         'Desarrollador Python/SQL y ayudante de laboratorio de Programación.',
         'Programamos juntos compartiendo pantalla para que entiendas la lógica de verdad.',
         ['Partir desde cero', 'Explicación práctica'],
         ['Lun-H5', 'Mar-H6', 'Jue-H6', 'Vie-H3', 'Sab-H3'], '#0E7490',
         ['Programación', 'Base de Datos'],
         [(5, 'Súper claro y cero enredado.'), (4, 'Excelente para destrabar tareas.')]),

        ('fernanda.espinoza@udd.cl', 'Fernanda Espinoza', 'Ingeniería Civil Industrial', '4to año', 'Ambos', 12500,
         'Ayudante de Estadística aplicada y Probabilidades.',
         'Te ayudo con distribuciones, pruebas de hipótesis y uso de calculadora/Python.',
         ['Preparar certamen', 'Resolver guías'],
         ['Mar-H5', 'Jue-H5', 'Vie-H3', 'Sab-H2'], '#0F766E',
         ['Estadística', 'Cálculo Diferencial'],
         [(5, 'Por fin entendí Bayes y distribución normal.'), (5, 'Muy paciente y ordenada.')]),

        ('gabriel.ortiz@udd.cl', 'Gabriel Ortiz', 'Ingeniería Civil Informática', '5to año', 'Presencial', 13000,
         '3 años haciendo clases particulares de Física I y Álgebra Lineal.',
         'Enfoque 100% práctico: teoría justa y muchos problemas resueltos en pizarra.',
         ['Resolver guías', 'Explicación práctica'],
         ['Lun-H6', 'Mar-H5', 'Jue-H5', 'Sab-H3'], '#065F46',
         ['Taller de Física I', 'Álgebra'],
         [(5, 'Muy buena onda y seca su metodología.'), (4, 'Recomendado si te cuesta física.')]),

        ('paula.contreras@udd.cl', 'Paula Contreras', 'Ingeniería Civil Industrial', '4to año', 'Online', 9000,
         'Mentora de Innovación Ágil y ayudante de Estadística.',
         'Te ayudo a estructurar sprints, validar prototipos y preparar presentaciones.',
         ['Trabajo en equipo', 'Explicación práctica'],
         ['Lun-H5', 'Mar-H4', 'Jue-H6', 'Vie-H3'], '#047857',
         ['Taller de Métodos de Innovación Ágiles', 'Estadística'],
         [(5, 'Nos ayudó a ordenar todo el proyecto antes de la entrega.'), (5, 'Súper accesible y clara.')]),

        ('nicolas.guzman@udd.cl', 'Nicolás Guzmán', 'Ingeniería Civil Informática', '5to año', 'Ambos', 14500,
         'Ayudante senior de Programación y Cálculo hace 4 semestres.',
         'Ideal para preparar pruebas difíciles o subir nota desde 4.0 a 6.5.',
         ['Preparar certamen', 'Explicación práctica'],
         ['Lun-H6', 'Mar-H5', 'Jue-H6', 'Sab-H2', 'Sab-H3'], '#0E7490',
         ['Programación', 'Cálculo Diferencial'],
         [(5, 'Crack total en Python y C.'), (5, 'Vale completamente la pena.')]),

        ('amanda.tapia@udd.cl', 'Amanda Tapia', 'Ingeniería Civil Industrial', '3er año', 'Presencial', 8500,
         'Tutora par en Plan Común para Álgebra y Física I.',
         'Clases cercanas desde cero, sin miedo a preguntar lo más básico.',
         ['Partir desde cero', 'Resolver guías'],
         ['Mar-H4', 'Mar-H5', 'Jue-H5', 'Sab-H2'], '#0F766E',
         ['Álgebra', 'Taller de Física I'],
         [(5, 'Mucha paciencia y súper económica.'), (5, 'Excelente disposición.')]),

        ('rodrigo.figueroa@udd.cl', 'Rodrigo Figueroa', 'Ingeniería Civil Informática', '4to año', 'Online', 11500,
         'Ayudante titular de Base de Datos y Desarrollo Web.',
         'Modelamiento entidad-relación, normalización, SQL avanzado y Python.',
         ['Explicación práctica', 'Resolver guías'],
         ['Lun-H5', 'Mar-H6', 'Jue-H6', 'Vie-H3'], '#065F46',
         ['Base de Datos', 'Programación'],
         [(5, 'Explicó joins y subconsultas en 20 minutos.'), (4, 'Muy buen tutor, rápido y directo.')]),
    ]

    for idx, (email, name, career, yr, mod, rate, exp, bio, interests, slots, color, c_names, revs) in enumerate(extra_tutors):
        if User.objects.filter(username=email).exists():
            continue
        u = User.objects.create_user(email, email, 'demo1234', first_name=name)
        p = Profile.objects.create(
            user=u, full_name=name, career=career, year_label=yr, modality=mod,
            hourly_rate=rate, experience=exp, bio=bio, primary_role='ayudante',
            interests=interests, availability_slots=slots, avatar_color=color, onboarding_completed=True,
        )
        for cn in c_names:
            if cn in courses:
                UserCourse.objects.get_or_create(profile=p, course=courses[cn], defaults={'role': 'ayudante'})
        for r_idx, (stars, comment) in enumerate(revs):
            if created_students:
                reviewer = created_students[(idx * 2 + r_idx) % len(created_students)]
                Review.objects.create(tutor=p, student=reviewer, rating=stars, comment=comment)

    # 8 grupos de estudio abiertos adicionales
    if len(created_students) >= 8:
        extra_groups = [
            (created_students[0], 'Cálculo Diferencial', 'Guía de Optimización y Tasas Relacionadas',
             'Resolviendo ejercicios difíciles paso a paso antes del control.', 'Lun', 'H5', 'Biblioteca · Piso 2', 'Presencial', ['Preparar certamen', 'Resolver guías'], 5),
            (created_students[1], 'Taller de Física I', 'Taller Dinámica Rotacional y Trabajo',
             'Traemos pautas de años pasados para comparar resultados.', 'Mar', 'H6', 'Salas de Estudio · Edificio A', 'Presencial', ['Preparar certamen', 'Trabajo en equipo'], 6),
            (created_students[2], 'Base de Datos', 'Práctica de Consultas SQL y Normalización',
             'Repasando MER y queries complejas en MySQL/SQLite.', 'Jue', 'H5', 'Online (Zoom / Meet)', 'Online', ['Explicación práctica', 'Trabajo en equipo'], 5),
            (created_students[3], 'Álgebra', 'Repaso Matrices y Sistemas Lineales',
             'Desde cero para asegurar buena base antes de la prueba.', 'Sab', 'H2', 'Biblioteca · Piso 2', 'Presencial', ['Partir desde cero', 'Resolver guías'], 4),
            (created_students[4], 'Estadística', 'Ejercicios de Probabilidad y Variables Aleatorias',
             'Hacemos la guía completa en bloque silencioso y luego comparamos.', 'Mar', 'H4', 'Salas de Estudio · Edificio A', 'Presencial', ['Estudio silencioso', 'Preparar certamen'], 5),
            (created_students[5], 'Programación', 'Club de Debugging · Python y Recursión',
             'Si te trabaste en un laboratorio, pásate y lo sacamos entre todos.', 'Jue', 'H6', 'Patio / Casino Central', 'Presencial', ['Explicación práctica', 'Resolver guías'], 6),
            (created_students[6], 'Taller de Métodos de Innovación Ágiles', 'Feedback de Prototipos y Pitch',
             'Probamos nuestras demos entre equipos para pulir la presentación.', 'Vie', 'H3', 'Salas de Estudio · Edificio A', 'Presencial', ['Trabajo en equipo', 'Preparar certamen'], 6),
            (created_students[7], 'Cálculo Diferencial', 'Repaso Sábado · Derivadas e Integrales',
             'Sesión online relajada para llegar tranquilo al lunes.', 'Sab', 'H3', 'Online (Zoom / Meet)', 'Online', ['Resolver guías', 'Explicación práctica'], 5),
        ]
        for creator, cname, title, desc, day, mod, loc, modality, ints, spots in extra_groups:
            if cname in courses:
                g = StudyGroup.objects.create(
                    creator=creator, course=courses[cname], title=title, description=desc,
                    day=day, module=mod, location=loc, modality=modality, interests=ints, max_spots=spots,
                )
                g.members.add(creator)
    # 1. Cuenta Demo (Ana)
    ana_u = User.objects.create_user('ana.demo@udd.cl', 'ana.demo@udd.cl', 'demo1234', first_name='Ana Morales')
    ana = Profile.objects.create(
        user=ana_u,
        full_name='Ana Morales',
        university='Universidad del Desarrollo',
        career='Ingeniería Civil Industrial',
        year_label='2do año',
        section='Sección 2',
        modality='Ambos',
        bio='Busco grupo para preparar certámenes de Cálculo y Física, y puedo apoyar en Estadística.',
        primary_role='estudiante',
        hourly_rate=10000,
        interests=['Preparar certamen', 'Resolver guías', 'Explicación práctica'],
        availability_slots=['Lun-H5', 'Lun-H6', 'Mar-H4', 'Mar-H5', 'Mar-H6', 'Jue-H5', 'Jue-H6', 'Vie-H3', 'Sab-H2', 'Sab-H3'],
        avatar_color='#0B4AA2',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=ana, course=courses['Cálculo Diferencial'], role='estudiante')
    UserCourse.objects.create(profile=ana, course=courses['Taller de Física I'], role='estudiante')
    UserCourse.objects.create(profile=ana, course=courses['Programación'], role='estudiante')
    UserCourse.objects.create(profile=ana, course=courses['Estadística'], role='ayudante')

    # 2. Compañero 1: Lucas (Estudiante)
    luc_u = User.objects.create_user('lucas.vera@udd.cl', 'lucas.vera@udd.cl', 'demo1234', first_name='Lucas Vera')
    lucas = Profile.objects.create(
        user=luc_u,
        full_name='Lucas Vera',
        career='Ingeniería Civil Informática',
        year_label='2do año',
        modality='Presencial',
        bio='Me cuesta optimizar derivadas, prefiero juntarnos en biblioteca a resolver guías pasadas.',
        primary_role='estudiante',
        interests=['Preparar certamen', 'Resolver guías', 'Trabajo en equipo'],
        availability_slots=['Lun-H5', 'Mar-H5', 'Mar-H6', 'Jue-H6', 'Sab-H2'],
        avatar_color='#1D4ED8',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=lucas, course=courses['Cálculo Diferencial'], role='estudiante')
    UserCourse.objects.create(profile=lucas, course=courses['Programación'], role='estudiante')

    # 3. Compañera 2: Sofía (Estudiante)
    sof_u = User.objects.create_user('sofia.mendez@udd.cl', 'sofia.mendez@udd.cl', 'demo1234', first_name='Sofía Méndez')
    sofia = Profile.objects.create(
        user=sof_u,
        full_name='Sofía Méndez',
        career='Ingeniería Civil Industrial',
        year_label='2do año',
        modality='Ambos',
        bio='Estudio con técnica Pomodoro y pizarra. Ideal armar trío para Física I y Cálculo.',
        primary_role='estudiante',
        interests=['Preparar certamen', 'Explicación práctica', 'Estudio silencioso'],
        availability_slots=['Mar-H4', 'Mar-H5', 'Jue-H5', 'Vie-H3', 'Sab-H3'],
        avatar_color='#0369A1',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=sofia, course=courses['Cálculo Diferencial'], role='estudiante')
    UserCourse.objects.create(profile=sofia, course=courses['Taller de Física I'], role='estudiante')
    UserCourse.objects.create(profile=sofia, course=courses['Taller de Métodos de Innovación Ágiles'], role='estudiante')

    # 4. Tutor Pagado 1: Matías Soto (Top Rated Cálculo y Física)
    mat_u = User.objects.create_user('matias.soto@udd.cl', 'matias.soto@udd.cl', 'demo1234', first_name='Matías Soto')
    matias = Profile.objects.create(
        user=mat_u,
        full_name='Matías Soto',
        career='Ingeniería Civil Informática',
        year_label='4to año',
        experience='3 semestres como ayudante titular de Cálculo Diferencial y Taller de Física I.',
        modality='Ambos',
        bio='Clases enfocadas en entender desde primeros principios y atacar ejercicios tipo certamen.',
        primary_role='ayudante',
        hourly_rate=12000,
        interests=['Preparar certamen', 'Resolver guías', 'Explicación práctica'],
        availability_slots=['Lun-H5', 'Lun-H6', 'Mar-H5', 'Jue-H5', 'Jue-H6', 'Sab-H2', 'Sab-H3'],
        avatar_color='#0F766E',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=matias, course=courses['Cálculo Diferencial'], role='ayudante')
    UserCourse.objects.create(profile=matias, course=courses['Taller de Física I'], role='ayudante')

    # 5. Tutora Pagada 2: Camila Rojas (Programación y Base de Datos)
    cam_u = User.objects.create_user('camila.rojas@udd.cl', 'camila.rojas@udd.cl', 'demo1234', first_name='Camila Rojas')
    camila = Profile.objects.create(
        user=cam_u,
        full_name='Camila Rojas',
        career='Ingeniería Civil Informática',
        year_label='4to año',
        experience='Ayudante de Programación (Python/C) y Base de Datos (SQL).',
        modality='Online',
        bio='Te ayudo a destrabar laboratorios, entender punteros/lógica y preparar pruebas prácticas.',
        primary_role='ayudante',
        hourly_rate=14000,
        interests=['Partir desde cero', 'Explicación práctica', 'Resolver guías'],
        availability_slots=['Lun-H6', 'Mar-H6', 'Mie-H7', 'Jue-H6', 'Vie-H3', 'Sab-H3'],
        avatar_color='#047857',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=camila, course=courses['Programación'], role='ayudante')
    UserCourse.objects.create(profile=camila, course=courses['Base de Datos'], role='ayudante')

    # 6. Tutor Pagado 3: Diego Paredes (Cálculo y Álgebra - más económico)
    die_u = User.objects.create_user('diego.paredes@udd.cl', 'diego.paredes@udd.cl', 'demo1234', first_name='Diego Paredes')
    diego = Profile.objects.create(
        user=die_u,
        full_name='Diego Paredes',
        career='Ingeniería Civil Industrial',
        year_label='3er año',
        experience='Ayudante de cátedra de Álgebra y tutor particular de Cálculo hace 1 año.',
        modality='Presencial',
        bio='Explico paso a paso sin asumir nada, ideal si necesitas partir desde cero antes del control.',
        primary_role='ayudante',
        hourly_rate=9500,
        interests=['Partir desde cero', 'Preparar certamen', 'Resolver guías'],
        availability_slots=['Mar-H4', 'Mar-H5', 'Jue-H5', 'Sab-H2'],
        avatar_color='#0E7490',
        onboarding_completed=True,
    )
    UserCourse.objects.create(profile=diego, course=courses['Cálculo Diferencial'], role='ayudante')
    UserCourse.objects.create(profile=diego, course=courses['Álgebra'], role='ayudante')

    # Reseñas reales en SQLite para los tutores
    Review.objects.create(tutor=matias, student=lucas, rating=5, comment='Explica clarísimo, salvé el certamen 1 gracias a sus guías.')
    Review.objects.create(tutor=matias, student=sofia, rating=5, comment='Súper ordenado y puntual en los bloques H.')
    Review.objects.create(tutor=camila, student=lucas, rating=5, comment='En un módulo me hizo entender recursión y ciclos al fin.')
    Review.objects.create(tutor=camila, student=ana, rating=4, comment='Muy buena disposición y ejemplos prácticos en código.')
    Review.objects.create(tutor=diego, student=sofia, rating=5, comment='Tiene demasiada paciencia para explicar desde cero.')
    Review.objects.create(tutor=diego, student=lucas, rating=4, comment='Buen precio y excelente trato.')

    # Grupos de estudio abiertos (aparecen mezclados con compañeros en "Grupos")
    g1 = StudyGroup.objects.create(
        creator=sofia,
        course=courses['Cálculo Diferencial'],
        title='Mesa Certamen 2 · Derivadas y Límites',
        description='Vamos a resolver los últimos 3 certámenes pasados en pizarra. Traigan dudas anotadas.',
        day='Mar',
        module='H5',
        location='Biblioteca · Piso 2',
        modality='Presencial',
        interests=['Preparar certamen', 'Resolver guías'],
        max_spots=5,
    )
    g1.members.add(sofia, lucas)

    g2 = StudyGroup.objects.create(
        creator=lucas,
        course=courses['Taller de Física I'],
        title='Repaso Dinámica y Leyes de Newton',
        description='Grupo colaborativo para hacer diagramas de cuerpo libre y ejercicios de la guía 4.',
        day='Jue',
        module='H5',
        location='Salas de Estudio · Edificio A',
        modality='Presencial',
        interests=['Resolver guías', 'Trabajo en equipo'],
        max_spots=4,
    )
    g2.members.add(lucas, sofia)

    g3 = StudyGroup.objects.create(
        creator=sofia,
        course=courses['Programación'],
        title='Maratón Sábado · Ejercicios de Laboratorio',
        description='Sesión relajada de sábado en la mañana para avanzar tareas y ayudarnos con errores.',
        day='Sab',
        module='H2',
        location='Online (Zoom / Meet)',
        modality='Online',
        interests=['Explicación práctica', 'Trabajo en equipo'],
        max_spots=6,
    )
    g3.members.add(sofia)

    # Sesiones iniciales confirmadas para Ana (para que "Sesiones" se vea viva desde el inicio)
    StudySession.objects.create(
        session_type='tutoria',
        course=courses['Cálculo Diferencial'],
        host=matias,
        guest=ana,
        title='Clase particular · Cálculo Diferencial',
        day='Mar',
        module='H6',
        session_date=next_date_for_day('Mar'),
        location='Biblioteca · Piso 2',
        price=matias.hourly_rate,
    )
    StudySession.objects.create(
        session_type='grupo',
        course=courses['Taller de Física I'],
        host=sofia,
        guest=ana,
        study_group=g2,
        title=g2.title,
        day='Jue',
        module='H5',
        session_date=next_date_for_day('Jue'),
        location='Salas de Estudio · Edificio A',
    )


def get_or_create_profile(user):
    profile, _ = Profile.objects.get_or_create(
        user=user,
        defaults={'full_name': user.first_name or user.username}
    )
    return profile


def welcome_view(request):
    ensure_demo_data()
    if request.user.is_authenticated:
        return redirect('discover_groups')
    return render(request, 'welcome.html')


def login_view(request):
    ensure_demo_data()
    if request.user.is_authenticated:
        return redirect('discover_groups')

    error = None
    email_value = ''
    if request.method == 'POST':
        email_value = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        user = authenticate(request, username=email_value, password=password)
        if user is not None:
            login(request, user)
            profile = get_or_create_profile(user)
            if not profile.onboarding_completed:
                return redirect('choose_role')
            return redirect('discover_groups')
        error = 'Correo o contraseña incorrecta.'

    return render(request, 'login.html', {'error': error, 'email_value': email_value})


def demo_login_view(request):
    ensure_demo_data()
    user = User.objects.get(username='ana.demo@udd.cl')
    login(request, user)
    return redirect('discover_groups')


def register_view(request):
    ensure_demo_data()
    if request.user.is_authenticated:
        return redirect('discover_groups')

    error = None
    form_data = {'full_name': '', 'email': ''}
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')
        form_data = {'full_name': full_name, 'email': email}

        if not full_name or not email or not password:
            error = 'Completa todos los campos obligatorios.'
        elif len(password) < 6:
            error = 'La contraseña debe tener al menos 6 caracteres.'
        elif password != password2:
            error = 'Las contraseñas no coinciden.'
        elif User.objects.filter(username=email).exists():
            error = 'Ya existe una cuenta registrada con ese correo.'
        else:
            user = User.objects.create_user(username=email, email=email, password=password, first_name=full_name)
            Profile.objects.create(user=user, full_name=full_name)
            login(request, user)
            return redirect('choose_role')

    return render(request, 'register.html', {'error': error, 'form_data': form_data})


def logout_view(request):
    logout(request)
    return redirect('welcome')


@login_required
def home_redirect_view(request):
    return redirect('discover_groups')


@login_required
def choose_role_view(request):
    profile = get_or_create_profile(request.user)
    if request.method == 'POST':
        role = request.POST.get('role', 'estudiante')
        if role in ['estudiante', 'ayudante']:
            profile.primary_role = role
            profile.save()
        return redirect('profile_edit')
    return render(request, 'choose_role.html', {'profile': profile})


@login_required
def profile_edit_view(request):
    ensure_demo_data()
    profile = get_or_create_profile(request.user)

    if request.method == 'POST':
        profile.full_name = request.POST.get('full_name', '').strip() or profile.full_name
        profile.university = request.POST.get('university', '').strip() or 'Universidad del Desarrollo'
        profile.career = request.POST.get('career', '').strip()
        profile.year_label = request.POST.get('year_label', '').strip() or '2do año'
        profile.section = request.POST.get('section', '').strip()
        profile.experience = request.POST.get('experience', '').strip()
        profile.modality = request.POST.get('modality', 'Ambos')
        profile.bio = request.POST.get('bio', '').strip()

        rate_raw = request.POST.get('hourly_rate', '').strip()
        if rate_raw.isdigit():
            profile.hourly_rate = int(rate_raw)

        # Intereses
        try:
            interests = json.loads(request.POST.get('interests_json', '[]'))
        except json.JSONDecodeError:
            interests = []
        profile.interests = [str(i) for i in interests if str(i).strip()]

        # Bloques horarios H1-H10 (Lun-Sab)
        try:
            slots = json.loads(request.POST.get('availability_json', '[]'))
        except json.JSONDecodeError:
            slots = []
        profile.availability_slots = sorted(list(set(slots)), key=slot_sort_key)

        profile.onboarding_completed = True
        profile.save()

        # Ramos y roles
        try:
            courses_list = json.loads(request.POST.get('courses_json', '[]'))
        except json.JSONDecodeError:
            courses_list = []

        UserCourse.objects.filter(profile=profile).delete()
        seen = set()
        for item in courses_list:
            c_name = str(item.get('name', '')).strip()
            c_role = item.get('role', profile.primary_role)
            if c_role not in ['estudiante', 'ayudante']:
                c_role = 'estudiante'
            if c_name and c_name.lower() not in seen:
                seen.add(c_name.lower())
                course_obj, _ = Course.objects.get_or_create(name=c_name)
                UserCourse.objects.create(profile=profile, course=course_obj, role=c_role)

        messages.success(request, 'Perfil y horario guardados')
        return redirect('discover_groups')

    existing_courses = [
        {'name': uc.course.name, 'role': uc.role}
        for uc in profile.user_courses.select_related('course')
    ]
    all_suggested = list(Course.objects.values_list('name', flat=True))

    return render(request, 'profile_edit.html', {
        'profile': profile,
        'existing_courses': existing_courses,
        'suggested_courses': all_suggested,
        'interest_options': INTEREST_OPTIONS,
        'days': DAYS,
        'modules': MODULES,
        'modalities': ['Presencial', 'Online', 'Ambos'],
    })


@login_required
def profile_view(request):
    profile = get_or_create_profile(request.user)
    user_courses = profile.user_courses.select_related('course').all()
    formatted_slots = [format_slot_label(s) for s in sorted(profile.availability_slots, key=slot_sort_key)]
    reviews = profile.reviews_received.select_related('student').all()[:5]
    return render(request, 'profile.html', {
        'profile': profile,
        'user_courses': user_courses,
        'formatted_slots': formatted_slots,
        'reviews': reviews,
        'active_tab': 'profile',
    })


@login_required
def discover_groups_view(request):
    """Pestaña 1: Mezcla inteligente de compañeros compatibles y grupos de estudio abiertos."""
    ensure_demo_data()
    profile = get_or_create_profile(request.user)
    all_courses = Course.objects.all()
    my_course_ids = list(profile.user_courses.values_list('course_id', flat=True))

    course_param = request.GET.get('course', '')
    selected_course = None
    if course_param.isdigit():
        selected_course = Course.objects.filter(id=int(course_param)).first()

    # Cursos sobre los que vamos a buscar
    if selected_course:
        target_course_ids = [selected_course.id]
    elif course_param == 'all' or not my_course_ids:
        target_course_ids = list(all_courses.values_list('id', flat=True))
    else:
        target_course_ids = my_course_ids

    dismissed = set(
        SwipeAction.objects.filter(profile=profile, action='pass').values_list('target_kind', 'target_id', 'course_id')
    )

    cards = []

    # A) Grupos de estudio abiertos
    groups_qs = StudyGroup.objects.filter(course_id__in=target_course_ids).select_related('course', 'creator').prefetch_related('members')
    for g in groups_qs:
        if profile in g.members.all():
            continue
        if g.members.count() >= g.max_spots:
            continue
        if ('group', g.id, g.course_id) in dismissed:
            continue

        score, overlap, common_interests = compute_group_score(
            profile.availability_slots, [g.slot_code], profile.interests, g.interests
        )
        cards.append({
            'kind': 'group',
            'target_id': g.id,
            'course': g.course,
            'title': g.title,
            'subtitle': f"Grupo abierto · {g.members.count()}/{g.max_spots} integrantes",
            'badge': 'GRUPO DE ESTUDIO',
            'avatar_initials': g.creator.initials,
            'avatar_color': '#0B4AA2',
            'description': g.description,
            'location': g.location,
            'modality': g.modality,
            'overlap_labels': [format_slot_label(s) for s in overlap],
            'fallback_slot': g.slot_label,
            'has_overlap': len(overlap) > 0,
            'interests': g.interests[:3],
            'common_interests': common_interests,
            'score': score,
            'creator_name': g.creator.full_name,
        })

    # B) Compañeros individuales del mismo ramo
    peers_qs = UserCourse.objects.filter(
        course_id__in=target_course_ids,
        role='estudiante'
    ).exclude(profile=profile).select_related('profile', 'course')

    for uc in peers_qs:
        peer = uc.profile
        if ('peer', peer.id, uc.course_id) in dismissed:
            continue
        score, overlap, common_interests = compute_group_score(
            profile.availability_slots, peer.availability_slots, profile.interests, peer.interests
        )
        fallback = format_slot_label(peer.availability_slots[0]) if peer.availability_slots else 'Horario por coordinar'
        cards.append({
            'kind': 'peer',
            'target_id': peer.id,
            'course': uc.course,
            'title': peer.full_name,
            'subtitle': f"{peer.career or 'Estudiante'} · {peer.year_label}",
            'badge': 'COMPAÑERO DE RAMO',
            'avatar_initials': peer.initials,
            'avatar_color': peer.avatar_color,
            'description': peer.bio or 'Busca armar grupo de estudio para este ramo.',
            'location': peer.modality,
            'modality': peer.modality,
            'overlap_labels': [format_slot_label(s) for s in overlap[:3]],
            'fallback_slot': fallback,
            'has_overlap': len(overlap) > 0,
            'interests': peer.interests[:3],
            'common_interests': common_interests,
            'score': score,
            'creator_name': peer.full_name,
        })

    # Ordenar por coincidencia horaria primero y luego mayor % match
    cards.sort(key=lambda x: (x['has_overlap'], x['score']), reverse=True)
    free_matches_count = sum(1 for c in cards if c['has_overlap'])

    return render(request, 'discover_groups.html', {
        'profile': profile,
        'courses': all_courses,
        'selected_course': selected_course,
        'course_param': course_param,
        'cards': cards,
        'current_card': cards[0] if cards else None,
        'total_cards': len(cards),
        'free_matches_count': free_matches_count,
        'has_slots': len(profile.availability_slots) > 0,
        'active_tab': 'groups',
    })


@login_required
def discover_tutors_view(request):
    """Pestaña 2: Match con tutores pagados según disponibilidad, intereses y rating."""
    ensure_demo_data()
    profile = get_or_create_profile(request.user)
    all_courses = Course.objects.all()
    my_course_ids = list(profile.user_courses.values_list('course_id', flat=True))

    course_param = request.GET.get('course', '')
    max_price = request.GET.get('max_price', '')
    min_rating = request.GET.get('min_rating', '')

    selected_course = None
    if course_param.isdigit():
        selected_course = Course.objects.filter(id=int(course_param)).first()

    if selected_course:
        target_course_ids = [selected_course.id]
    elif course_param == 'all' or not my_course_ids:
        target_course_ids = list(all_courses.values_list('id', flat=True))
    else:
        target_course_ids = my_course_ids

    dismissed = set(
        SwipeAction.objects.filter(profile=profile, action='pass', target_kind='tutor').values_list('target_id', 'course_id')
    )

    tutors_qs = UserCourse.objects.filter(
        course_id__in=target_course_ids,
        role='ayudante'
    ).exclude(profile=profile).select_related('profile', 'course').prefetch_related('profile__reviews_received')

    cards = []
    for uc in tutors_qs:
        tutor = uc.profile
        if (tutor.id, uc.course_id) in dismissed:
            continue
        if max_price.isdigit() and tutor.hourly_rate > int(max_price):
            continue
        rating = tutor.avg_rating
        try:
            if min_rating and rating < float(min_rating):
                continue
        except ValueError:
            pass

        score, overlap, common_interests = compute_tutor_score(
            profile.availability_slots, tutor.availability_slots, rating, profile.interests, tutor.interests
        )
        last_review = tutor.reviews_received.first()
        fallback = format_slot_label(tutor.availability_slots[0]) if tutor.availability_slots else 'Por coordinar'

        cards.append({
            'kind': 'tutor',
            'target_id': tutor.id,
            'course': uc.course,
            'tutor': tutor,
            'rating': rating,
            'review_count': tutor.review_count,
            'last_review': last_review,
            'overlap_labels': [format_slot_label(s) for s in overlap[:3]],
            'fallback_slot': fallback,
            'has_overlap': len(overlap) > 0,
            'interests': tutor.interests[:3],
            'common_interests': common_interests,
            'score': score,
        })

    cards.sort(key=lambda x: (x['has_overlap'], x['score'], x['rating']), reverse=True)
    free_matches_count = sum(1 for c in cards if c['has_overlap'])

    return render(request, 'discover_tutors.html', {
        'profile': profile,
        'courses': all_courses,
        'selected_course': selected_course,
        'course_param': course_param,
        'max_price': max_price,
        'min_rating': min_rating,
        'cards': cards,
        'current_card': cards[0] if cards else None,
        'total_cards': len(cards),
        'free_matches_count': free_matches_count,
        'has_slots': len(profile.availability_slots) > 0,
        'active_tab': 'tutors',
    })


@login_required
def swipe_pass_view(request):
    if request.method == 'POST':
        profile = get_or_create_profile(request.user)
        kind = request.POST.get('kind', '')
        target_id = request.POST.get('target_id', '')
        course_id = request.POST.get('course_id', '')
        if kind in ['peer', 'group', 'tutor'] and target_id.isdigit() and course_id.isdigit():
            SwipeAction.objects.update_or_create(
                profile=profile,
                target_kind=kind,
                target_id=int(target_id),
                course_id=int(course_id),
                defaults={'action': 'pass'},
            )
    next_url = request.POST.get('next', '')
    return redirect(next_url if next_url else 'discover_groups')


@login_required
def reset_passes_view(request, section):
    profile = get_or_create_profile(request.user)
    if section == 'tutors':
        SwipeAction.objects.filter(profile=profile, action='pass', target_kind='tutor').delete()
        messages.success(request, 'Tutores descartados restaurados')
        return redirect('discover_tutors')
    else:
        SwipeAction.objects.filter(profile=profile, action='pass', target_kind__in=['peer', 'group']).delete()
        messages.success(request, 'Grupos y compañeros restaurados')
        return redirect('discover_groups')


@login_required
def match_confirm_view(request, kind, target_id, course_id):
    """Pantalla intermedia '¡Ambos están libres!' con match inmediato y confirmación."""
    profile = get_or_create_profile(request.user)
    course = get_object_or_404(Course, id=course_id)

    study_group = None
    price = None
    if kind == 'group':
        study_group = get_object_or_404(StudyGroup, id=target_id)
        partner = study_group.creator
        session_type = 'grupo'
        default_title = study_group.title
        target_slots = [study_group.slot_code]
        default_location = study_group.location
    elif kind == 'tutor':
        partner = get_object_or_404(Profile, id=target_id)
        session_type = 'tutoria'
        default_title = f"Clase particular · {course.name}"
        target_slots = partner.availability_slots or ['Mar-H5']
        price = partner.hourly_rate
        default_location = 'Online (Zoom / Meet)' if partner.modality == 'Online' else 'Biblioteca · Piso 2'
    else:
        kind = 'peer'
        partner = get_object_or_404(Profile, id=target_id)
        session_type = 'grupo'
        default_title = f"Estudio en dupla · {course.name}"
        target_slots = partner.availability_slots or ['Mar-H5']
        default_location = 'Biblioteca · Piso 2'

    # Calcular módulos en común; si no hay coincidencia exacta, ofrecer módulos del otro perfil
    overlap = sorted(list(set(profile.availability_slots) & set(target_slots)), key=slot_sort_key)
    available_codes = overlap if overlap else sorted(target_slots, key=slot_sort_key)
    if not available_codes:
        available_codes = ['Mar-H5']

    slot_options = []
    for code in available_codes:
        d, m = code.split('-')
        dt = next_date_for_day(d)
        slot_options.append({
            'code': code,
            'day': d,
            'module': m,
            'date_label': f"{d} {dt.day} {MONTH_SHORT[dt.month]}",
            'time_range': MODULE_TIMES.get(m, ''),
            'is_overlap': code in overlap,
        })

    if request.method == 'POST':
        chosen_slot = request.POST.get('slot_code', available_codes[0])
        chosen_location = request.POST.get('location', default_location).strip() or default_location
        d, m = chosen_slot.split('-')

        session = StudySession.objects.create(
            session_type=session_type,
            course=course,
            host=partner,
            guest=profile,
            study_group=study_group,
            title=default_title,
            day=d,
            module=m,
            session_date=next_date_for_day(d),
            location=chosen_location,
            price=price,
        )

        if study_group:
            study_group.members.add(profile)

        SwipeAction.objects.update_or_create(
            profile=profile,
            target_kind=kind,
            target_id=target_id,
            course=course,
            defaults={'action': 'match'},
        )

        messages.success(request, '¡Sesión confirmada y agregada a tu calendario!')
        return redirect('sessions')

    return render(request, 'match_confirm.html', {
        'profile': profile,
        'kind': kind,
        'partner': partner,
        'study_group': study_group,
        'course': course,
        'default_title': default_title,
        'slot_options': slot_options,
        'has_exact_overlap': len(overlap) > 0,
        'campus_places': CAMPUS_PLACES,
        'default_location': default_location,
        'price': price,
        'formatted_price': f"${price:,}".replace(",", ".") if price else 'Gratis',
    })


@login_required
def create_group_view(request):
    ensure_demo_data()
    profile = get_or_create_profile(request.user)
    courses = Course.objects.all()
    error = None

    if request.method == 'POST':
        course_name = request.POST.get('course_name', '').strip()
        custom_course = request.POST.get('custom_course', '').strip()
        final_course = custom_course if custom_course else course_name
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        day = request.POST.get('day', 'Mar')
        module = request.POST.get('module', 'H5')
        location = request.POST.get('location', 'Biblioteca · Piso 2')
        modality = 'Online' if 'Online' in location else 'Presencial'
        max_spots_raw = request.POST.get('max_spots', '5')
        selected_interests = request.POST.getlist('interests')

        if not final_course or not title or not description:
            error = 'Completa ramo, título y descripción.'
        else:
            course_obj, _ = Course.objects.get_or_create(name=final_course)
            try:
                max_spots = max(2, int(max_spots_raw))
            except ValueError:
                max_spots = 5

            group = StudyGroup.objects.create(
                creator=profile,
                course=course_obj,
                title=title,
                description=description,
                day=day,
                module=module,
                location=location,
                modality=modality,
                interests=selected_interests,
                max_spots=max_spots,
            )
            group.members.add(profile)

            # También agregarlo al calendario de sesiones del creador
            StudySession.objects.create(
                session_type='grupo',
                course=course_obj,
                host=profile,
                guest=profile,
                study_group=group,
                title=title,
                day=day,
                module=module,
                session_date=next_date_for_day(day),
                location=location,
            )
            messages.success(request, 'Grupo creado y agendado en tus sesiones')
            return redirect('sessions')

    return render(request, 'create_group.html', {
        'profile': profile,
        'courses': courses,
        'days': DAYS,
        'modules': MODULES,
        'campus_places': CAMPUS_PLACES,
        'interest_options': INTEREST_OPTIONS,
        'error': error,
        'active_tab': 'groups',
    })


@login_required
def sessions_view(request):
    profile = get_or_create_profile(request.user)
    selected_day = request.GET.get('day', '')

    all_sessions = StudySession.objects.filter(
        Q(host=profile) | Q(guest=profile) | Q(study_group__members=profile),
        status='confirmada'
    ).select_related('course', 'host', 'guest', 'study_group').prefetch_related('study_group__members').distinct()

    days_with_sessions = set(all_sessions.values_list('day', flat=True))

    week_strip = []
    for code, full_name in DAYS:
        dt = next_date_for_day(code)
        week_strip.append({
            'code': code,
            'short': code[0],
            'label': code,
            'day_num': dt.day,
            'has_sessions': code in days_with_sessions,
        })

    filtered_sessions = all_sessions.filter(day=selected_day) if selected_day in DAY_INDEX else all_sessions

    session_items = []
    for s in filtered_sessions:
        existing_review = Review.objects.filter(session=s).first()
        session_items.append({
            'obj': s,
            'month_short': MONTH_SHORT[s.session_date.month],
            'day_num': s.session_date.day,
            'can_rate': (s.session_type == 'tutoria' and s.host != profile and existing_review is None),
            'existing_review': existing_review,
        })

    return render(request, 'sessions.html', {
        'profile': profile,
        'week_strip': week_strip,
        'selected_day': selected_day,
        'session_items': session_items,
        'total_count': len(session_items),
        'active_tab': 'sessions',
    })


@login_required
def cancel_session_view(request, session_id):
    if request.method == 'POST':
        profile = get_or_create_profile(request.user)
        session = get_object_or_404(StudySession, id=session_id)
        if session.guest == profile or session.host == profile:
            session.status = 'cancelada'
            session.save()
            if session.study_group and session.study_group.creator != profile:
                session.study_group.members.remove(profile)
            messages.success(request, 'Sesión cancelada')
    return redirect('sessions')


@login_required
def rate_session_view(request, session_id):
    if request.method == 'POST':
        profile = get_or_create_profile(request.user)
        session = get_object_or_404(StudySession, id=session_id, session_type='tutoria')
        if session.host != profile and not Review.objects.filter(session=session).exists():
            try:
                stars = max(1, min(5, int(request.POST.get('rating', '5'))))
            except ValueError:
                stars = 5
            comment = request.POST.get('comment', '').strip()
            Review.objects.create(
                tutor=session.host,
                student=profile,
                session=session,
                rating=stars,
                comment=comment,
            )
            messages.success(request, f'¡Calificaste a {session.host.first_name_display} con {stars}★!')
    return redirect('sessions')