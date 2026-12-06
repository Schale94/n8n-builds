FROM nginx:alpine
COPY <<"EOF_0" /usr/share/nginx/html/index.html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contact us (demo)</title>
<style>
  body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: #f6f7f9; color: #1c2430; margin: 0; }
  main { max-width: 520px; margin: 40px auto; padding: 0 16px; }
  .demo { background: #fff3cd; border: 1px solid #e6cf7a; border-radius: 6px; padding: 10px 12px; font-size: 14px; margin-bottom: 20px; }
  h1 { font-size: 24px; margin: 0 0 16px; }
  label { display: block; font-size: 14px; margin: 14px 0 4px; }
  input, textarea { width: 100%; box-sizing: border-box; padding: 9px 10px; font: inherit; border: 1px solid #c4cad4; border-radius: 6px; background: #fff; }
  textarea { min-height: 140px; resize: vertical; }
  button { margin-top: 20px; padding: 10px 18px; font: inherit; font-weight: 600; color: #fff; background: #2b5fd9; border: 0; border-radius: 6px; cursor: pointer; }
  button:hover { background: #2250bb; }
  .hp { position: absolute; left: -9999px; width: 1px; height: 1px; overflow: hidden; }
</style>
</head>
<body>
<main>
  <div class="demo">Demo form. Do not submit real personal data.</div>
  <h1>Contact us</h1>
  <form method="POST" action="{{N8N_WEBHOOK_URL}}" enctype="application/x-www-form-urlencoded">
    <label for="name">Name</label>
    <input id="name" name="name" type="text" required maxlength="100" autocomplete="name">

    <label for="email">E-mail</label>
    <input id="email" name="email" type="email" required maxlength="200" autocomplete="email">

    <label for="company">Company (optional)</label>
    <input id="company" name="company" type="text" maxlength="100" autocomplete="organization">

    <label for="message">How can we help?</label>
    <textarea id="message" name="message" required minlength="10" maxlength="4000"></textarea>

    <div class="hp" aria-hidden="true">
      <label for="website">Leave this field empty</label>
      <input id="website" name="website" type="text" tabindex="-1" autocomplete="off">
    </div>

    <button type="submit">Send</button>
  </form>
</main>
</body>
</html>
EOF_0
COPY <<"EOF_1" /usr/share/nginx/html/thanks.html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Thank you (demo)</title>
<style>
  body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: #f6f7f9; color: #1c2430; margin: 0; }
  main { max-width: 520px; margin: 60px auto; padding: 0 16px; }
  h1 { font-size: 24px; }
</style>
</head>
<body>
<main>
  <h1>Thank you</h1>
  <p>Your message was received. This is a demo form, so nobody will reply.</p>
  <p><a href="index.html">Back to the form</a></p>
</main>
</body>
</html>
EOF_1
COPY <<"EOF_2" /usr/share/nginx/html/error.html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Something went wrong (demo)</title>
<style>
  body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: #f6f7f9; color: #1c2430; margin: 0; }
  main { max-width: 520px; margin: 60px auto; padding: 0 16px; }
  h1 { font-size: 24px; }
</style>
</head>
<body>
<main>
  <h1>We could not accept your message</h1>
  <p>Please check that the e-mail address is valid and the message is between 10 and 4000 characters.</p>
  <p><a href="index.html">Back to the form</a></p>
</main>
</body>
</html>
EOF_2
