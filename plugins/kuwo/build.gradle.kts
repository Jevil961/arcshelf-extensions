plugins { id("com.android.application") }
android {
    namespace = "com.arcshelf.extension.kuwo"
    compileSdk = 36
    defaultConfig { applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = 3; versionName = "1.0.2" }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
dependencies { implementation(project(":sdk")) }
