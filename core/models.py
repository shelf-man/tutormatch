from django.db import models
from django.contrib.auth.models import User

DAYS = [
    ('Lun', 'Lunes'),
    ('Mar', 'Martes'),
    ('Mie', 'Miércoles'),
    ('Jue', 'Jueves'),
    ('Vie', 'Viernes'),
    ('Sab', 'Sábado'),
]

MODULES = [
    ('H1', '08:30 - 09:40'),
    ('H2', '09:50 - 11:00'),
    ('H3', '11:10 - 12:20'),
    ('H4', '12:30 - 13:40'),
    ('H5', '13:50 - 15:00'),
    ('H6', '15:10 - 16:20'),
    ('H7', '16:30 - 17:40'),
    ('H8', '17:50 - 19:00'),
    ('H9', '19:10 - 20:20'),
    ('H10', '20:30 - 21:40'),
]

DAY_LABELS = dict(DAYS)
MODULE_TIMES = dict(MODULES)

INTEREST_OPTIONS = [
    'Preparar certamen',
    'Resolver guías',
    'Partir desde cero',
    'Explicación práctica',
    'Estudio silencioso',
    'Trabajo en equipo',
]

CAMPUS_PLACES = [
    'Biblioteca · Piso 2',
    'Salas de Estudio · Edificio A',
    'Patio / Casino Central',
    'Online (Zoom / Meet)',
]


def format_slot_label(slot_code):
    try:
        day, mod = slot_code.split('-')
        return f"{day} · {mod} ({MODULE_TIMES.get(mod, '')})"
    except ValueError:
        return slot_code


class Course(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Profile(models.Model):
    ROLE_CHOICES = [
        ('estudiante', 'Estudiante'),
        ('ayudante', 'Ayudante'),
    ]
    MODALITY_CHOICES = [
        ('Presencial', 'Presencial'),
        ('Online', 'Online'),
        ('Ambos', 'Ambos'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=120)
    university = models.CharField(max_length=120, blank=True, default='Universidad del Desarrollo')
    career = models.CharField(max_length=120, blank=True, default='')
    year_label = models.CharField(max_length=40, blank=True, default='3er año')
    section = models.CharField(max_length=80, blank=True, default='')
    experience = models.TextField(blank=True, default='')
    modality = models.CharField(max_length=30, choices=MODALITY_CHOICES, default='Ambos')
    bio = models.TextField(blank=True, default='')
    primary_role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='estudiante')
    hourly_rate = models.PositiveIntegerField(default=10000)
    interests = models.JSONField(default=list, blank=True)
    availability_slots = models.JSONField(default=list, blank=True)
    avatar_color = models.CharField(max_length=20, default='#0B4AA2')
    onboarding_completed = models.BooleanField(default=False)

    def __str__(self):
        return self.full_name or self.user.username

    @property
    def initials(self):
        parts = [p for p in self.full_name.strip().split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        if len(parts) == 1:
            return parts[0][:2].upper()
        return self.user.username[:2].upper()

    @property
    def first_name_display(self):
        parts = [p for p in self.full_name.strip().split() if p]
        return parts[0] if parts else self.user.username

    @property
    def is_estudiante(self):
        if self.user_courses.exists():
            return self.user_courses.filter(role='estudiante').exists()
        return self.primary_role == 'estudiante'

    @property
    def is_ayudante(self):
        if self.user_courses.exists():
            return self.user_courses.filter(role='ayudante').exists()
        return self.primary_role == 'ayudante'

    @property
    def review_count(self):
        return self.reviews_received.count()

    @property
    def avg_rating(self):
        reviews = self.reviews_received.all()
        if not reviews.exists():
            return 0.0
        total = sum(r.rating for r in reviews)
        return round(total / reviews.count(), 1)

    @property
    def formatted_rate(self):
        return f"${self.hourly_rate:,}".replace(",", ".")


class UserCourse(models.Model):
    ROLE_CHOICES = [
        ('estudiante', 'Estudiante'),
        ('ayudante', 'Ayudante'),
    ]

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='user_courses')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='estudiante')

    class Meta:
        unique_together = ('profile', 'course')

    def __str__(self):
        return f"{self.profile.full_name} - {self.course.name} ({self.role})"


class StudyGroup(models.Model):
    creator = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='created_groups')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='study_groups')
    title = models.CharField(max_length=140)
    description = models.TextField()
    day = models.CharField(max_length=5, choices=DAYS)
    module = models.CharField(max_length=5, choices=MODULES)
    location = models.CharField(max_length=120, default='Biblioteca · Piso 2')
    modality = models.CharField(max_length=20, default='Presencial')
    interests = models.JSONField(default=list, blank=True)
    max_spots = models.PositiveIntegerField(default=5)
    members = models.ManyToManyField(Profile, blank=True, related_name='joined_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.course.name})"

    @property
    def slot_code(self):
        return f"{self.day}-{self.module}"

    @property
    def slot_label(self):
        return format_slot_label(self.slot_code)


class StudySession(models.Model):
    SESSION_TYPE_CHOICES = [
        ('grupo', 'Grupo de estudio'),
        ('tutoria', 'Clase particular'),
    ]
    STATUS_CHOICES = [
        ('confirmada', 'Confirmada'),
        ('cancelada', 'Cancelada'),
    ]

    session_type = models.CharField(max_length=20, choices=SESSION_TYPE_CHOICES)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='sessions')
    host = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='hosted_sessions')
    guest = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='booked_sessions')
    study_group = models.ForeignKey(StudyGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    title = models.CharField(max_length=150)
    day = models.CharField(max_length=5, choices=DAYS)
    module = models.CharField(max_length=5, choices=MODULES)
    session_date = models.DateField()
    location = models.CharField(max_length=120)
    price = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='confirmada')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['session_date', 'module']

    def __str__(self):
        return f"{self.title} ({self.day} {self.module})"

    @property
    def time_range(self):
        return MODULE_TIMES.get(self.module, '')

    @property
    def formatted_price(self):
        if self.price and self.price > 0:
            return f"${self.price:,}".replace(",", ".")
        return "Gratis"


class Review(models.Model):
    tutor = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='reviews_received')
    student = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='reviews_given')
    session = models.OneToOneField(StudySession, on_delete=models.SET_NULL, null=True, blank=True, related_name='review')
    rating = models.PositiveSmallIntegerField(default=5)
    comment = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.tutor.full_name} - {self.rating}★"


class SwipeAction(models.Model):
    KIND_CHOICES = [
        ('peer', 'Compañero'),
        ('group', 'Grupo'),
        ('tutor', 'Tutor'),
    ]
    ACTION_CHOICES = [
        ('pass', 'Descartado'),
        ('match', 'Match'),
    ]

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='swipes')
    target_kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    target_id = models.PositiveIntegerField()
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('profile', 'target_kind', 'target_id', 'course')