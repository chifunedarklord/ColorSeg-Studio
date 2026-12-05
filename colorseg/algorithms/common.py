

class Cancelled(Exception):
    pass



def check_cancel(cancel):
    if cancel and cancel():
        raise Cancelled('Đã hủy xử lý.')

