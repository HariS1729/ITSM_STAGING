<#import "template.ftl" as layout>
<@layout.registrationLayout displayMessage=!messagesPerField.existsError('username'); section>
    <#if section = "header">
        ${msg("loginAccountTitle")}
    <#elseif section = "form">
        <form id="kc-form-login" action="${url.loginAction}" method="post" onsubmit="login.disabled = true; return true;">
            <label class="ps-field" for="username">
                <span>${msg("usernameOrEmail")}</span>
                <input tabindex="1" id="username" name="username" value="${(login.username!'')}" type="email" autofocus autocomplete="username" aria-invalid="<#if messagesPerField.existsError('username')>true</#if>">
            </label>
            <#if messagesPerField.existsError('username')>
                <p class="ps-field-error">${kcSanitize(messagesPerField.get('username'))?no_esc}</p>
            </#if>
            <button tabindex="2" class="ps-submit" name="login" id="kc-login" type="submit">${msg("doLogIn")}</button>
        </form>
    </#if>
</@layout.registrationLayout>
