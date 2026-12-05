import cv2
import numpy as np
from ..core.images import image_array


class ProjectStateMixin:
    def processing_payload(self):
        import base64
        def encode(array):
            ok,buffer=cv2.imencode('.png',array)
            if not ok:raise ValueError('Không mã hóa được ảnh dự án.')
            return base64.b64encode(buffer).decode('ascii')
        data={'image_data':encode(cv2.cvtColor(image_array(self.canvas.image),cv2.COLOR_RGB2BGR)), 'settings':self.config(),'method_index':self.method_combo.currentIndex(),'evaluation':{'ignore_boundary':self.ignore_boundary.isChecked()},'post_settings':{'operation':self.morph_combo.currentText(),'kernel_index':self.kernel_combo.currentIndex(),'shape':self.kernel_shape.currentData(),'iterations':self.morph_iterations.value(),'threshold':self.blur_threshold.value(),'protect_seeds':self.protect_seeds.isChecked()}}
        if self.reference is not None:data['reference_data']=encode(self.reference)
        def pack(result):
            packed={k:result[k] for k in ['method','seconds','config','post_steps']}
            packed.update(mask=encode(result['mask']),post_mask=encode(result['post_mask']),post_base_mask=encode(result.get('post_base_mask',result['mask'])))
            for key in ['time','strokes','input_signature','info']:
                if key in result:packed[key]=({k:v for k,v in result[key].items() if isinstance(v,(str,int,float,bool))} if key=='info' else result[key])
            return packed
        if self.result:data['result']=pack(self.result)
        if self.run_history:data['history']=[pack(item) for item in self.run_history]
        return data


    def restore_processing(self,data):
        import base64
        def decode(value):
            result=cv2.imdecode(np.frombuffer(base64.b64decode(value),np.uint8),cv2.IMREAD_GRAYSCALE)
            if result is None or result.shape!=(self.canvas.image.height(),self.canvas.image.width()):raise ValueError('Mặt nạ dự án không hợp lệ hoặc khác kích thước ảnh.')
            return result
        self.ignore_boundary.setChecked(data.get('evaluation',{}).get('ignore_boundary',False))
        post=data.get('post_settings',{}); self.protect_seeds.setChecked(post.get('protect_seeds',True)); self.morph_combo.setCurrentText(post.get('operation','Opening')); self.kernel_combo.setCurrentIndex(post.get('kernel_index',0)); self.kernel_shape.setCurrentIndex(max(0,self.kernel_shape.findData(post.get('shape','Ellipse')))); self.morph_iterations.setValue(post.get('iterations',1)); self.blur_threshold.setValue(post.get('threshold',127))
        cfg=data.get('settings',{})
        self.refine_band.setValue(cfg.get('refine_band',5)); self.lab_k_iterations.setValue(cfg.get('k_iterations',60)); self.lab_space.setCurrentText(cfg.get('space','RGB')); self.lab_init.setCurrentText(cfg.get('initialization','K-Means++')); self.lab_channel.setCurrentText(cfg.get('channel','Grayscale')); self.lab_invert.setChecked(cfg.get('invert',False)); self.lab_auto.setChecked(cfg.get('auto_polarity',True)); self.method_combo.setCurrentIndex(data.get('method_index',0))
        if data.get('reference_data'):
            self.reference=decode(data['reference_data']); self.reference_label.setText('Mặt nạ tham chiếu từ tệp dự án')
        if data.get('result'):
            r=data['result']; self.result={**r,'mask':decode(r['mask']),'post_mask':decode(r['post_mask']),'post_base_mask':decode(r.get('post_base_mask',r['post_mask'])),'info':r.get('info',{})}
            self.store_run()
        if data.get('history'):
            current=self.result; self.run_history=[]
            for item in data['history']:
                self.result={**item,'mask':decode(item['mask']),'post_mask':decode(item['post_mask']),'post_base_mask':decode(item.get('post_base_mask',item['post_mask'])),'info':item.get('info',{})}
                self.store_run()
                self.run_history[-1]['strokes']=item.get('strokes',[])
                self.run_history[-1]['time']=item.get('time',self.run_history[-1]['time'])
            self.result=current
            for row,item in enumerate(self.run_history):
                from PySide6.QtWidgets import QTableWidgetItem
                self.runs_table.setItem(row,0,QTableWidgetItem(item['time']))
        self.refresh_results()

