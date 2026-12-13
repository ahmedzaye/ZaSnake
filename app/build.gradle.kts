plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.gms.google-services")
}

android {
    namespace = "com.ahmedzayed.zasnake"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.zayedart.zasnake"
        minSdk = 24
        targetSdk = 36
        // Next candidate for Play release; verify code 6 is unused in Play Console.
        versionCode = 6
        versionName = "1.0.3"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildFeatures { 
        compose = true
        buildConfig = true
    }

    // Public connection settings only; never place the OAuth client secret in Android.
    // The Cloud Run gateway is deployed but gated OFF until E2E testing is complete.
    val webClientId = providers.gradleProperty("pgsWebClientId")
        .orElse("914975720790-no2qad2ptl94655u5o03phhtldjj2idd.apps.googleusercontent.com").get()
    val billingGatewayUrl = providers.gradleProperty("billingGatewayUrl")
        .orElse("https://zasnake-billing-gateway-staging-a4wjdske6q-ew.a.run.app").get()
    // Billing stays disabled in all normal builds; internal testing must opt in.
    val billingIntegrationEnabled = providers.gradleProperty("billingIntegrationEnabled")
        .orElse("false").get().equals("true", ignoreCase = true)
    if (billingIntegrationEnabled) {
        require(webClientId.endsWith(".apps.googleusercontent.com")) {
            "pgsWebClientId must be a Web OAuth client ID"
        }
        require(billingGatewayUrl.startsWith("https://") &&
            billingGatewayUrl.endsWith(".run.app")) {
            "billingGatewayUrl must point to the App Check gateway"
        }
    }
    defaultConfig {
        buildConfigField("String", "PGS_WEB_CLIENT_ID", "\"$webClientId\"")
        buildConfigField("String", "BILLING_BASE_URL",
            "\"$billingGatewayUrl\"")
        buildConfigField("boolean", "BILLING_INTEGRATION_ENABLED",
            billingIntegrationEnabled.toString())
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions { jvmTarget = "17" }

    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }

    buildTypes {
        release {
            // Version 6 ships without IAP. Even an explicit Gradle opt-in must not
            // enable paid checkout in the publishable release variant.
            buildConfigField("boolean", "BILLING_INTEGRATION_ENABLED", "false")
            isMinifyEnabled = true
            isShrinkResources = true

            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt")
            )
        }
    }
}

dependencies {
    // Firebase core only. Firebase client analytics, Firestore and auth are NOT enabled here.
    // FirebaseInitProvider is disabled in AndroidManifest.xml; MainActivity initializes
    // Firebase core after the age gate for adult players only.
    implementation(platform("com.google.firebase:firebase-bom:35.0.2"))
    implementation("com.google.firebase:firebase-common")
    implementation("com.google.firebase:firebase-appcheck-playintegrity")
    // Debug tokens must not ship in release APKs or AABs.
    debugImplementation("com.google.firebase:firebase-appcheck-debug")

    val composeBom = platform("androidx.compose:compose-bom:2025.12.01")
    implementation(composeBom)
    androidTestImplementation(composeBom)

    implementation("androidx.core:core-ktx:1.17.0")
    implementation("androidx.activity:activity-compose:1.12.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.9.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.9.4")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.animation:animation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.datastore:datastore-preferences:1.2.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")

    // AdMob and UMP remain age-gated by MainActivity.
    // Both variants use the publisher's real AdMob IDs. Register debug devices as test devices.
    implementation("com.google.android.gms:play-services-ads:25.5.0")
    implementation("com.google.android.ump:user-messaging-platform:4.0.0")

    // Billing checkout remains gated by an explicit build flag and the private server.
    implementation("com.android.billingclient:billing:8.0.0")

    // Google Play Games Services v2; needs Console OAuth, SHA-1 and achievement IDs.
    implementation("com.google.android.gms:play-services-games-v2:22.1.0")

    debugImplementation("androidx.compose.ui:ui-tooling")
    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.6.1")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")

    implementation("androidx.fragment:fragment:1.9.0")
}
