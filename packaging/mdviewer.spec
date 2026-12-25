Name:           mdviewer
Version:        1.0.0
Release:        1
Summary:        Read local Markdown files in rendered and raw views
License:        MIT
URL:            https://github.com/KhudadadKhawari/MDViewer
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3 >= 3.10
Requires:       python3-tkinter
Requires:       python3-markdown-it-py
Requires:       python3-cairo

%description
MDViewer is a read-only Markdown viewer with a heading outline, light and dark
themes, text search, and selection of individual table rows and columns.

%prep
%setup -q

%install
sh packaging/install.sh "%{buildroot}"

%files
%license LICENSE
%{_bindir}/mdview
%{_datadir}/applications/mdview.desktop
%{_datadir}/icons/hicolor/scalable/apps/mdview.svg
%{_datadir}/doc/mdview/
%{_datadir}/mdviewer/
