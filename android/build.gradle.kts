buildscript {
    repositories { google(); mavenCentral() }
    // the Navigation SDK needs Kotlin 2.3 or newer; the Android plugin brings an older one
    dependencies { classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.3.0") }
}
plugins { id("com.android.application") version "9.0.1" apply false }
