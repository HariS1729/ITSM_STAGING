<#macro registrationLayout bodyClass="" displayInfo=false displayMessage=true displayRequiredFields=false showAnotherWayIfPresent=true>
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>${msg("loginTitle")}</title>
    <link rel="icon" href="${url.resourcesPath}/img/logo.jpg">
    <link rel="stylesheet" href="${url.resourcesPath}/css/login.css">
</head>
<body>
<main class="ps-shell">
    <section class="ps-brand">
        <img class="ps-logo" src="${url.resourcesPath}/img/logo.jpg" alt="">
        <p class="ps-kicker">${msg("prosecureSuite")}</p>
        <h1>${msg("prosecureProduct")}</h1>
        <p class="ps-lead">${msg("prosecureLead")}</p>
    </section>
    <section class="ps-panel">
        <div class="ps-card">
            <header class="ps-card-head">
                <h2><#nested "header"></h2>
                <p>${msg("prosecureTenantHint")}</p>
            </header>
            <#if displayMessage && message?has_content && (message.type != 'warning' || !isAppInitiatedAction??)>
                <p class="ps-alert ps-alert-${message.type}">${kcSanitize(msg(message.summary))?no_esc}</p>
            </#if>
            <#nested "form">
            <#if displayInfo>
                <div class="ps-info"><#nested "info"></div>
            </#if>
            <#nested "socialProviders">
        </div>
    </section>
</main>
</body>
</html>
</#macro>
