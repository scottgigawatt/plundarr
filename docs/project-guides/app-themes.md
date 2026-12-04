# Switch application themes in your browser

Use a single palette selector for Radarr, Sonarr, Sonarr Anime, Lidarr, Prowlarr, Bazarr, NZBGet, SABnzbd, Duplicati, Tautulli, and locally served Plex Web. You can change colors while the apps are running. This is a personal browser setting. Each browser profile chooses its own apps and palette.

## Set up your apps

You need the [Stylus browser extension](https://add0n.com/stylus.html) for Chrome or Firefox and the browser URL for each app you want to theme. The browser fetches stylesheets from [theme.park](https://docs.theme-park.dev/setup/#stylus-method). For SABnzbd, select **Glitter Light** in its [interface settings](https://docs.theme-park.dev/themes/sabnzbd/).

1. Open the [Plundarr app themes userstyle](../assets/stylesheets/plundarr.user.css) in a browser with Stylus enabled and select **Install style**. When reading on GitHub, open the file and choose **Raw** first.
2. Open **Stylus → Manage**. Select the configuration gear beside **Plundarr app themes**.
3. Enter each app's base URL with the scheme, port if needed, and any reverse-proxy base path. For example, enter `http://nas.example:7878` for Radarr or `https://media.example/sonarr` for Sonarr. Omit the trailing slash, page name, and query string. Leave unused apps blank.
4. Choose **Palette → nord**. Select **Save** if automatic saving is off. Open an app at its configured address. Switch to **dracula** to see the palette change across the configured tabs.

## Change or remove the palette

Return to the same gear whenever you want another palette. Disable **Plundarr app themes** in Stylus to restore the apps' own appearance. Clear one base URL to restore just that app.

If the colors stay the same, check the address and any proxy base path, allow Stylus to run on that site, and reload the tab. If the site's content security policy blocks the remote stylesheet, leave the policy in place and disable the style for that app.
