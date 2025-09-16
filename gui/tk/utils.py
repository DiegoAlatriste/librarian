from tkinter import filedialog


def select_folder(variable_ref, folder_name):
    selected_folder = filedialog.askdirectory(initialdir=variable_ref.get(), mustexist=True,
                                              title="Select the %s folder" % folder_name)
    variable_ref.set(selected_folder)
