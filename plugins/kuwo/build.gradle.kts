plugins { id("com.android.application") }
android {
    namespace = "com.arcshelf.extension.kuwo"
    compileSdk = 36
    defaultConfig { applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = 2; versionName = "1.0.1" }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
dependencies { implementation(project(":sdk")) }
