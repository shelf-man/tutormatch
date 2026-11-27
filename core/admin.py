from django.contrib import admin
from .models import Course, Profile, UserCourse, StudyGroup, StudySession, Review, SwipeAction

admin.site.register(Course)
admin.site.register(Profile)
admin.site.register(UserCourse)
admin.site.register(StudyGroup)
admin.site.register(StudySession)
admin.site.register(Review)
admin.site.register(SwipeAction)