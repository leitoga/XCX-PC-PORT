// Native Linux GTK3 + WebKit2GTK-4.1 Desktop Wrapper for Xenoblade Chronicles X Installer & Launcher.
#include <gtk/gtk.h>
#include <webkit2/webkit2.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>

static pid_t g_backend_pid = -1;

static void stop_backend() {
    if (g_backend_pid > 0) {
        kill(g_backend_pid, SIGTERM);
        waitpid(g_backend_pid, nullptr, 0);
        g_backend_pid = -1;
    }
}

static gboolean on_close_request(WebKitWebView*, gpointer user_data) {
    gtk_window_close(GTK_WINDOW(user_data));
    return TRUE;
}

static std::string start_backend(const std::filesystem::path& installer_dir) {
    int pipefd[2];
    if (pipe(pipefd) != 0) return {};
    pid_t pid = fork();
    if (pid == 0) {
        close(pipefd[0]);
        dup2(pipefd[1], STDOUT_FILENO);
        close(pipefd[1]);
        std::string script = (installer_dir / "backend.py").string();
        execlp("python3", "python3", script.c_str(), "--port", "0", nullptr);
        _exit(127);
    }
    close(pipefd[1]);
    g_backend_pid = pid;
    FILE* fp = fdopen(pipefd[0], "r");
    char line[512] = {};
    std::string url;
    if (fp && fgets(line, sizeof(line), fp)) {
        const char* prefix = "XCX_INSTALLER_READY ";
        if (std::strncmp(line, prefix, std::strlen(prefix)) == 0) {
            url = line + std::strlen(prefix);
            while (!url.empty() && (url.back() == '\n' || url.back() == '\r')) url.pop_back();
        }
    }
    if (fp) fclose(fp);
    return url;
}

int main(int argc, char** argv) {
    std::filesystem::path exe = std::filesystem::canonical("/proc/self/exe");
    std::filesystem::path installer_dir = exe.parent_path();
    if (const char* appdir = std::getenv("APPDIR"); appdir && *appdir) {
        std::filesystem::path bundled = std::filesystem::path(appdir) / "usr" / "share" / "xcx-port" / "installer";
        if (std::filesystem::exists(bundled / "backend.py")) installer_dir = bundled;
    }

    std::string url = start_backend(installer_dir);
    if (url.empty()) {
        std::fprintf(stderr, "Failed to start installer backend.py\n");
        stop_backend();
        return 1;
    }

    gtk_init(&argc, &argv);
    if (GtkSettings* st = gtk_settings_get_default()) {
        g_object_set(st, "gtk-application-prefer-dark-theme", TRUE, nullptr);
    }

    GtkWidget* win = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(win), "Xenoblade Chronicles X — Switch 2 Edition Installer");
    gtk_window_set_default_size(GTK_WINDOW(win), 1240, 760);
    gtk_window_set_position(GTK_WINDOW(win), GTK_WIN_POS_CENTER);
    std::filesystem::path icon_path = installer_dir / "ui" / "assets" / "menu_logo.png";
    if (std::filesystem::exists(icon_path)) {
        gtk_window_set_icon_from_file(GTK_WINDOW(win), icon_path.c_str(), nullptr);
    }

    WebKitWebView* webview = WEBKIT_WEB_VIEW(webkit_web_view_new());
    GdkRGBA bg = {0.078, 0.094, 0.090, 1.0};
    webkit_web_view_set_background_color(webview, &bg);
    gtk_container_add(GTK_CONTAINER(win), GTK_WIDGET(webview));

    g_signal_connect(win, "destroy", G_CALLBACK(gtk_main_quit), nullptr);
    g_signal_connect(webview, "close", G_CALLBACK(on_close_request), win);

    webkit_web_view_load_uri(webview, url.c_str());
    gtk_widget_show_all(win);
    gtk_main();

    stop_backend();
    return 0;
}
