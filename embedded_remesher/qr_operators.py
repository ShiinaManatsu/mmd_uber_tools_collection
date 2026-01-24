import bpy

import os
import stat  # for mac fix chmod
import subprocess
import sys
import platform
import shutil
import tempfile
import time

# --- global variables ---
verboseDebug = False


# ----- misc functions -----
# print() fait un print dans la console windows (terminal)
# console_print() fait un print dans la Python console si elle est ouverte !   (+ print in windows terminal)
def console_print(*args, clear=False):
    s = " ".join([str(arg) for arg in args])
    print(s)
    for a in bpy.context.screen.areas:
        if a.type == 'CONSOLE':
            c = {}
            c['area'] = a
            c['space_data'] = a.spaces.active
            c['region'] = a.regions[-1]
            c['window'] = bpy.context.window
            c['screen'] = bpy.context.screen

            if clear:
                bpy.ops.console.clear(c)

            for line in s.split("\n"):
                bpy.ops.console.scrollback_append(c, text=line)
                if (verboseDebug):
                    print(line)


def unixifyPath(path):
    path = path.replace('\\', '/')
    return path


def getQREngineFolder():
    return os.path.join(os.path.dirname(os.path.realpath(__file__)), 'Engine')


def export_selected_mesh_fbx(filepath):
    bpy.ops.export_scene.fbx(filepath=filepath, use_selection=True)

# NB: the imported objects are automatically selected.


def import_mesh_fbx(filepath):
    # https://docs.blender.org/api/blender2.8/bpy.ops.import_scene.html
    bpy.ops.import_scene.fbx(filepath=filepath)

    sel_objects = bpy.context.selected_objects
    if len(sel_objects) >= 1:
        retopo_object = sel_objects[0]
        # 2.79 : bpy.context.scene.objects.active = retopo_object
        bpy.context.view_layer.objects.active = retopo_object
        # bpy.context.render_layer.objects.active = retopo_object


# return (ProgressValue, ProgressText)      (specific values : -10="no progress file")
def update_progress_bar(theOp):

    ProgressText = ""

    # read progress file:
    progressLines = []
    try:
        pf = open(theOp.progressFilename, "r")
        progressLines = pf.read().splitlines()
        pf.close()
    except Exception:
        return -10, ""

    if len(progressLines) >= 1:
        # console_print(progressLines[0])
        try:
            # value in [0,1] or <0 : error
            ProgressValueFloat = float(progressLines[0])
        except Exception:
            console_print(' Progress error...')

        if ProgressValueFloat != None:
            if (ProgressValueFloat < 0):
                if len(progressLines) >= 2:
                    ProgressText = progressLines[1]
                return ProgressValueFloat, ProgressText

            # Succeded ?
            if ProgressValueFloat == 2:
                return ProgressValueFloat, ""

            newPBarValue = int((99.0 * ProgressValueFloat + 1.0))

            # update Blender progress
            # wm = bpy.context.window_manager
            # wm.progress_update(newPBarValue)

            # INFO:
            theOp.report({'INFO'}, "REMESHING:"+str(newPBarValue)+"% (ESC=Abort)")

            # force redraw
            # bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)

            # console_print("更新进度: " + str(newPBarValue) + "\n")

            return ProgressValueFloat, ProgressText

    # check process is running:
    if (theOp.remeshProcess.poll() != None):
        ProgressValueFloat = -3    # this means that the remesher crashed
        ProgressText = "REMESH ERROR! (-3)"
        return ProgressValueFloat, ProgressText

    ProgressValueFloat = -11
    ProgressText = "REMESH ERROR!(Reading process file failed)"
    return ProgressValueFloat, ProgressText


def fixExecutableMode(path):
    st = os.stat(path)
    # NB:S_IEXEC=executeByUser    S_IXUSR=executeByUser    S_IXGRP=executeByGroup    S_IXOTH=executeByOther
    newMode = st.st_mode | (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if (st.st_mode != newMode):
        os.chmod(path, newMode)


# def IsQuadRemesherEngineInstalled(enginePath):
# return os.path.exists(enginePath)

# return values:
# 0 : nothing done
# 1 : if the QuadRemesher has been installed
# 2,3 : if the QuadRemesher has not been downloaded/installed : error!
# NB: enginePath can be either xremesh or xrLicenseManager
def InstallQuadRemesherEngineIfNeeded(op, context, enginePath):
    if not os.path.exists(enginePath):
        console_print("找不到引擎：正在下载和安装...("+enginePath+")")

        op.report({'WARNING'}, "下载QuadRemesher引擎...")
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)

        # test invoke
        # context.window_manager.invoke_confirm(self, event)

        # if (op.ReCallFromTimer_DownloadMsgDone != True):
        # op.report({'INFO'}, "下载QuadRemesher引擎...")
        # bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)

        # engineFolder = os.path.join(script_folder, "QuadRemesherEngine")
        engineFolder = getQREngineFolder()
        if not os.path.exists(engineFolder):
            os.makedirs(engineFolder)

        # download first  (NB: python version = 3.7 in Blender 2.8)
        isMacOSX = (platform.system() == "Darwin") or (
            platform.system() == "macosx")
        try:
            # zip_file_name = os.path.join(script_folder, "install_engine.zip")
            zip_file_name = os.path.join(engineFolder, "../install_engine.zip")
            import urllib.request
            if isMacOSX:
                urllib.request.urlretrieve(
                    "http://exoside.com/quadremesherdata/quad_remesher_engine_1.0_macOS.zip", zip_file_name)
            else:
                urllib.request.urlretrieve(
                    "https://exoside.com/quadremesherdata/quad_remesher_engine_1.0_win.zip", zip_file_name)
            if not os.path.exists(zip_file_name):
                op.report({'ERROR'}, "下载四边Remesher引擎失败.")
                return 2
        except Exception:
            import traceback
            console_print("安装刷新器引擎错误：下载失败" +
                          str(traceback.format_exc()) + "\n")
            op.report({'ERROR'}, "下载四边Remesher引擎失败.")
            return 2

        # then unzip
        op.report({'WARNING'}, "解压缩QuadRemesher引擎...")
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        try:
            from zipfile import ZipFile
            with ZipFile(zip_file_name, 'r') as zip:
                zip.extractall(engineFolder)
                # return 1

            # return 1
        except Exception:
            import traceback
            console_print("安装修补程序引擎错误：解压缩失败" +
                          str(traceback.format_exc()) + "\n")
            op.report({'ERROR'}, "无法解压缩四边Remesher引擎.")
            return 3

        # delete zip
        os.remove(zip_file_name)

        # fix executable mode:
        if isMacOSX:
            fixExecutableMode(os.path.join(engineFolder, 'xremesh'))
            fixExecutableMode(os.path.join(
                engineFolder, 'xrLicenseManager.app/Contents/MacOS/xrLicenseManager'))

        return 1

    return 0


def setSelectedObjectShadeFlat(context):
    try:
        sel_objects = context.selected_objects
        if len(sel_objects) != 1:
            return
        obj = sel_objects[0]
        for f in obj.data.polygons:
            f.use_smooth = False
    except Exception:
        import traceback
        console_print("setSelectedObjectShadeFlat error" +
                      str(traceback.format_exc()) + "\n")


def doRemeshing_Start(theOp, context):
    # print("------- 名称 = ------")
    # print(__name__)  # -> "quad_remesher.qr_operators"
    # console_print(__name__)
    # print("------ 脚本/插件 ------")
    # print(bpy.utils.user_resource('SCRIPTS', "addons")) # OK can use it!
    # print("------__文件__------")
    # print(__file__)  # -> the real path !!!

    # addon_name = __name__.split(".")[0]
    # prefs = bpy.context.preferences.addons[addon_name].preferences
    # args = generate_command_line_args(theOp, prefs)

    # reset data:
    theOp.the_input_object = None
    theOp.retopoFilename = None
    theOp.progressFilename = None
    theOp.IsRemeshing = False

    props = bpy.context.scene.softbody_mesh

    # check selection
    sel_objects = context.selected_objects
    if len(sel_objects) != 1:
        theOp.report({'ERROR'}, "Please select only on object")
        return
    theOp.the_input_object = sel_objects[0]
    if theOp.the_input_object.type != 'MESH':
        theOp.report({'ERROR'}, "Selection must be a mesh object")
        return

    # ------------ 0 - set folders and path ----------------
    isMacOSX = (platform.system() == "Darwin") or (
        platform.system() == "macosx")
    if isMacOSX:
        QRTempFolder = "/var/tmp/Exoside"
    else:
        QRTempFolder = os.path.join(tempfile.gettempdir(), "Exoside")
    # console_print("TempFolder = "+ QRTempFolder + "\n")

    if not os.path.exists(QRTempFolder):
        os.makedirs(QRTempFolder)

    export_path = os.path.join(QRTempFolder, "QuadRemesher/Blender")
    export_path = unixifyPath(export_path)

    if not os.path.exists(export_path):
        os.makedirs(export_path)

    settingsFilename = os.path.join(export_path, 'RetopoSettings.txt')
    inputFilename = os.path.join(export_path, 'inputMesh.fbx')
    theOp.retopoFilename = os.path.join(export_path, 'retopo.fbx')
    theOp.progressFilename = os.path.join(export_path, 'progress.txt')

    engineFolder = getQREngineFolder()
    # script_folder = os.path.dirname(os.path.realpath(__file__))
    if isMacOSX:
        enginePath = os.path.join(engineFolder, "xremesh")
    else:
        enginePath = os.path.join(engineFolder, "xremesh.exe")

    # unixify path
    inputFilename = unixifyPath(inputFilename)
    theOp.retopoFilename = unixifyPath(theOp.retopoFilename)
    settingsFilename = unixifyPath(settingsFilename)
    enginePath = unixifyPath(enginePath)

    installRes = InstallQuadRemesherEngineIfNeeded(theOp, context, enginePath)
    if installRes == 1:  # 1 = Installed
        theOp.report({'WARNING'}, "QuadRemesher installed...")
    if installRes >= 2:  # 2 or 3 or 4
        return

    # -------------- 1 - Export mesh + settings ---------------
    # 1.1 - Write settings file
    settings_file = open(settingsFilename, "w")
    settings_file.write('HostApp=Blender\n')
    settings_file.write('FileIn="%s"\n' % inputFilename)
    settings_file.write('FileOut="%s"\n' % theOp.retopoFilename)
    settings_file.write('ProgressFile="%s"\n' % theOp.progressFilename)

    settings_file.write("TargetQuadCount=%s\n" %
                        str(getattr(props, 'target_count')))
    settings_file.write("CurvatureAdaptivness=%s\n" %
                        str(getattr(props, 'adaptive_size')))
    settings_file.write("ExactQuadCount=%d\n" % False)

    settings_file.write("UseVertexColorMap=%s\n" % str(False))

    settings_file.write("UseMaterialIds=%d\n" % False)
    settings_file.write("UseIndexedNormals=%d\n" % False)
    settings_file.write("AutoDetectHardEdges=%d\n" % True)

    symAxisText = ''
    if getattr(props, 'symmetry_x'):
        symAxisText = symAxisText + 'X'
    if getattr(props, 'symmetry_y'):
        symAxisText = symAxisText + 'Y'
    if getattr(props, 'symmetry_z'):
        symAxisText = symAxisText + 'Z'
        
    settings_file.write('SymAxis=%s\n' % symAxisText)
    settings_file.write("SymLocal=1\n")

    settings_file.close()

    # 1.2 - Export Selected Mesh
    export_selected_mesh_fbx(inputFilename)

    # --------------- 2 - Start Remeshing ------------
    try:
        if (os.path.isfile(theOp.retopoFilename)):
            os.remove(theOp.retopoFilename)
        if (os.path.isfile(theOp.progressFilename)):
            os.remove(theOp.progressFilename)

        # NB: Popen automatically add quotes around parameters when there are SPACES inside
        theOp.remeshProcess = subprocess.Popen(
            [enginePath, "-s", settingsFilename])
        if (verboseDebug):
            print("  -> Op.remesh = " + str(theOp.remeshProcess) + "\n")

    except Exception:
        import traceback
        print(str(traceback.format_exc()))
        theOp.report({'ERROR'}, "REMESH ERROR....")
        return

    theOp.IsRemeshing = True
    theOp.StartRemeshingTime = time.time()

    if (verboseDebug):
        console_print("Op.remesh: " + str(theOp.remeshProcess) + "\n")

    return


def doRemeshing_Finish(theOp, context):
    # ----------------- 3 - Import Remeshing result -------------------------
    # mode is changed by fbx-import: need to save and restore it
    current_mode = bpy.context.object.mode

    # first hide the selected object
    # NB: 2.8 only, 2.7 must use 'hide'
    theOp.the_input_object.hide_set(state=True)

    # get the Smooth/Flat shading value of the input object (assuming constant all over the mesh...)
    inputUseSmoothShading = True
    try:
        if len(theOp.the_input_object.data.polygons) >= 1:
            inputUseSmoothShading = theOp.the_input_object.data.polygons[0].use_smooth
            if (verboseDebug):
                print("poly[0] : use_smooth = %d" % (inputUseSmoothShading))
    except Exception:
        pass

    # then import result (and automatically select it)
    import_mesh_fbx(theOp.retopoFilename)

    # set the shade flat/smooth... (NB: by default, the output retopo.fbx has no normals -> Blender imports it as Shade Smooth (tested with 2.80))
    if inputUseSmoothShading == False:
        setSelectedObjectShadeFlat(context)

    # restore previous mode
    bpy.ops.object.mode_set(mode=current_mode)


# --------------- Main Operator called when <<Remesh It>> is pressed! -------
class EmbeddedRemesh_OT_remesh(bpy.types.Operator):
    bl_idname = "ubertools.remesh"
    bl_label = "Do remesh"
    bl_options = {'REGISTER', 'UNDO'}

    # class variables
    remeshProcess = None
    IsRemeshing = False
    retopoFilename = ""
    progressFilename = ""
    Aborted = False
    StartRemeshingTime = 0

    @classmethod
    def poll(self, context):
        return True

    def execute(self, context):
        # console_print("调用execute!!!")

        doRemeshing_Start(self, context)

        if (self.IsRemeshing):
            wm = context.window_manager
            # add timer
            self.timer = wm.event_timer_add(0.3, window=context.window)
            wm.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        else:
            return {'FINISHED'}

    # reset things (for FINISHED or CANCELLED)
    def onEndingOperator(self, context, isSuccess):
        wm = context.window_manager
        if self.timer != None:
            wm.event_timer_remove(self.timer)
            self.timer = None
        self.IsRemeshing = False
        self.remeshProcess = None
        self.retopoFilename = ""
        self.progressFilename = ""
        self.Aborted = False
        self.StartRemeshingTime = 0
        if hasattr(bpy.types.Scene, "remesh_callback"):
            bpy.types.Scene.remesh_callback()

    def modal(self, context, event):
        if event.type in {'ESC'}:
            self.report({'INFO'}, "REMESH CANCELLED !")
            self.onEndingOperator(context, False)
            return {'CANCELLED'}

        if event.type == 'TIMER':
            # update progress bar
            ProgressValueFloat, ProgressText = update_progress_bar(self)

            # Choose: RUNNING/FINISHED/CANCELLED
            CurTimeFromStart = time.time() - self.StartRemeshingTime
            if ProgressValueFloat == -10:   # no progress file found
                if CurTimeFromStart > 2:   # after 2 seconds without progressFile..
                    console_print('after 2 seconds without progressFile..')
                if CurTimeFromStart > 40:   # after 40 seconds without progressFile..
                    console_print('after 40 seconds without progressFile..')
                    self.report({'ERROR'}, "REMESH FAILED!")
                    self.onEndingOperator(context, False)
                    return {'FINISHED'}

            elif ProgressValueFloat == -11:   # BadSyntax in ProgressFile
                return {'RUNNING_MODAL'}

            elif ProgressValueFloat == -2:   # in EULA or Activation: User will have to click Remesh It again !
                return {'FINISHED'}

            elif ProgressValueFloat < 0:  # error returned
                console_print(' Error. ProgressValueFloat=' +
                              str(ProgressValueFloat))
                self.onEndingOperator(context, False)
                self.report({'ERROR'}, "REMESH FAILED!")
                return {'FINISHED'}

            elif ProgressValueFloat == 2:   # SUCCESS -> import the result
                doRemeshing_Finish(self, context)

                self.onEndingOperator(context, True)
                self.report({'INFO'}, "Softbody Created!")

                return {'FINISHED'}

            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}
        # return {'PASS_THROUGH'}

    def invoke(self, context, event):
        self.execute(context)

        if self.IsRemeshing:
            return {'RUNNING_MODAL'}
        else:
            return {'FINISHED'}

    def cancel(self, context):
        console_print("CANCELLED")
        self.onEndingOperator(context, False)
        return {'CANCELLED'}
