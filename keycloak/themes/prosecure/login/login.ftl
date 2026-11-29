<#import "template.ftl" as layout>
<@layout.registrationLayout displayMessage=!messagesPerField.existsError('username','password') displayInfo=realm.password && realm.registrationAllowed && !registrationDisabled??; section>
    <#if section = "header">
        ${msg("loginAccountTitle")}
    <#elseif section = "form">
        <#if social?? && social.providers?? && social.providers?has_content>
            <div class="ps-tenants">
                <p class="ps-label">${msg("prosecureCompanySignIn")}</p>
                <ul class="ps-tenant-list">
                    <#list social.providers as identityProvider>
                        <li>
                            <#assign provider = (identityProvider.providerId!identityProvider.alias!'')?lower_case>
                            <a id="social-${identityProvider.alias}" class="ps-tenant" href="${identityProvider.loginUrl}">
                                <#if provider?contains("google")>
                                    <img src="${url.resourcesPath}/img/google.svg" alt="">
                                <#elseif provider?contains("microsoft")>
                                    <img src="${url.resourcesPath}/img/microsoft.svg" alt="">
                                </#if>
                                <span>${identityProvider.displayName!}</span>
                            </a>
                        </li>
                    </#list>
                </ul>
            </div>
        </#if>
        <#if realm.password>
            <#if social?? && social.providers?? && social.providers?has_content>
                <p class="ps-divider"><span>${msg("prosecureDivider")}</span></p>
            </#if>
            <form id="kc-form-login" action="${url.loginAction}" method="post" onsubmit="login.disabled = true; return true;">
                <#if !usernameHidden??>
                    <label class="ps-field" for="username">
                        <span>${msg("usernameOrEmail")}</span>
                        <input tabindex="1" id="username" name="username" value="${(login.username!'')}" type="text" autofocus autocomplete="username" aria-invalid="<#if messagesPerField.existsError('username','password')>true</#if>">
                    </label>
                </#if>
                <label class="ps-field" for="password">
                    <span>${msg("password")}</span>
                    <input tabindex="2" id="password" name="password" type="password" autocomplete="current-password" aria-invalid="<#if messagesPerField.existsError('username','password')>true</#if>">
                </label>
                <#if messagesPerField.existsError('username','password')>
                    <p class="ps-field-error">${kcSanitize(messagesPerField.getFirstError('username','password'))?no_esc}</p>
                </#if>
                <div class="ps-row">
                    <#if realm.rememberMe && !usernameHidden??>
                        <label class="ps-check" for="rememberMe">
                            <input tabindex="3" id="rememberMe" name="rememberMe" type="checkbox" <#if login.rememberMe??>checked</#if>>
                            <span>${msg("rememberMe")}</span>
                        </label>
                    <#else>
                        <span></span>
                    </#if>
                    <#if realm.resetPasswordAllowed>
                        <a tabindex="5" href="${url.loginResetCredentialsUrl}">${msg("doForgotPassword")}</a>
                    </#if>
                </div>
                <button tabindex="4" class="ps-submit" name="login" id="kc-login" type="submit">${msg("doLogIn")}</button>
            </form>
        </#if>
    <#elseif section = "info">
        <#if realm.password && realm.registrationAllowed && !registrationDisabled??>
            <span>${msg("noAccount")} <a tabindex="6" href="${url.registrationUrl}">${msg("doRegister")}</a></span>
        </#if>
    </#if>
</@layout.registrationLayout>
