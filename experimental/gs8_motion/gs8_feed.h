/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Input-only bridge for the exact controller bound to this test driver.
 * The app already reads 0x12 on the usbhid sibling. This node accepts one
 * report at a time, never sends USB traffic or forwards key/button events.
 * A disconnected file may outlive the interface but not target its successor.
 */
#ifndef GS8_FEED_H
#define GS8_FEED_H

#include <linux/kref.h>
#include <linux/miscdevice.h>
#include <linux/mutex.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/unaligned.h>
#include <linux/workqueue.h>

struct gs8_stream {
	struct kref refs;
	struct miscdevice node;
	char name[64];
	struct mutex lock;
	struct input_dev *sensor;
	struct delayed_work timeout;
	unsigned long deadline;
	bool opened, paused, live;
};

struct gs8_feed {
	struct gs8_stream *stream;
};

static void gs8_free_stream(struct kref *refs)
{
	kfree(container_of(refs, struct gs8_stream, refs));
}

/* Called with lock held. Zero means no sample, never fabricate gravity. */
static void gs8_silence(struct gs8_stream *s)
{
	int i;

	if (!s->live)
		return;
	for (i = 0; i < 6; i++)
		input_report_abs(s->sensor, ABS_X + i, 0);
	input_sync(s->sensor);
	s->live = false;
}

static void gs8_expire(struct work_struct *work)
{
	struct gs8_stream *s = container_of(to_delayed_work(work), struct gs8_stream, timeout);

	mutex_lock(&s->lock);
	if (s->live && time_after_eq(jiffies, s->deadline))
		gs8_silence(s);
	mutex_unlock(&s->lock);
}

static int gs8_open_stream(struct inode *inode, struct file *file)
{
	struct gs8_stream *s = container_of(file->private_data, struct gs8_stream, node);
	int ret = 0;

	mutex_lock(&s->lock);
	if (!s->sensor || s->paused)
		ret = -ENODEV;
	else if (s->opened)
		ret = -EBUSY;
	else {
		kref_get(&s->refs);
		s->opened = true;
		file->private_data = s;
	}
	mutex_unlock(&s->lock);
	return ret;
}

static int gs8_close_stream(struct inode *inode, struct file *file)
{
	struct gs8_stream *s = file->private_data;

	mutex_lock(&s->lock);
	gs8_silence(s);
	s->opened = false;
	mutex_unlock(&s->lock);
	kref_put(&s->refs, gs8_free_stream);
	return 0;
}

static ssize_t gs8_write_stream(struct file *file, const char __user *data,
				size_t len, loff_t *offset)
{
	struct gs8_stream *s = file->private_data;
	const unsigned long wait = msecs_to_jiffies(200);
	u8 d[64];
	int i, rc = sizeof(d);

	if (len != sizeof(d))
		return -EINVAL;
	if (copy_from_user(d, data, sizeof(d)))
		return -EFAULT;
	if (d[0] != 0x12 || !memchr_inv(d + 1, 0, 4) || d[12] || d[25] ||
	    !memchr_inv(d + 19, 0, 6))
		return -EINVAL;
	mutex_lock(&s->lock);
	if (!s->sensor || s->paused) {
		rc = -ENODEV;
		goto out;
	}
	for (i = 0; i < 3; i++) {
		s32 g = (s16)get_unaligned_le16(d + 13 + 2 * i);
		s32 a = (s16)get_unaligned_le16(d + 19 + 2 * i);

		/* 2000 dps full scale, output in 1/1000 dps. */
		input_report_abs(s->sensor, ABS_RX + i, DIV_ROUND_CLOSEST(g * 15625, 256));
		input_report_abs(s->sensor, ABS_X + i, a);
	}
	input_sync(s->sensor);
	s->deadline = jiffies + wait;
	s->live = true;
	mod_delayed_work(system_percpu_wq, &s->timeout, wait);
out:
	mutex_unlock(&s->lock);
	return rc;
}

static const struct file_operations gs8_stream_ops = {
	.owner = THIS_MODULE,
	.open = gs8_open_stream,
	.release = gs8_close_stream,
	.write = gs8_write_stream,
};

static int gs8_feed_start(struct gs8_feed *feed, struct usb_interface *intf,
			  struct input_dev *sensor)
{
	struct gs8_stream *s;
	int ret;

	s = kzalloc_obj(*s, GFP_KERNEL);
	if (!s)
		return -ENOMEM;
	kref_init(&s->refs);
	mutex_init(&s->lock);
	INIT_DELAYED_WORK(&s->timeout, gs8_expire);
	s->sensor = sensor;
	snprintf(s->name, sizeof(s->name), "gs8-motion-%s",
		 dev_name(&interface_to_usbdev(intf)->dev));
	s->node.minor = MISC_DYNAMIC_MINOR;
	s->node.name = s->name;
	s->node.parent = &intf->dev;
	s->node.fops = &gs8_stream_ops;
	s->node.mode = 0200;
	ret = misc_register(&s->node);
	if (ret) {
		kfree(s);
		return ret;
	}
	feed->stream = s;
	return 0;
}

static void gs8_feed_pause(struct gs8_feed *feed)
{
	struct gs8_stream *s = feed->stream;

	mutex_lock(&s->lock);
	s->paused = true;
	gs8_silence(s);
	mutex_unlock(&s->lock);
	cancel_delayed_work_sync(&s->timeout);
}

static int gs8_feed_resume(struct gs8_feed *feed)
{
	struct gs8_stream *s = feed->stream;

	mutex_lock(&s->lock);
	s->paused = false;
	mutex_unlock(&s->lock);
	return 0;
}

static void gs8_feed_stop(struct gs8_feed *feed)
{
	struct gs8_stream *s = feed->stream;

	if (!s)
		return;
	misc_deregister(&s->node);
	gs8_feed_pause(feed);
	mutex_lock(&s->lock);
	s->sensor = NULL;
	mutex_unlock(&s->lock);
	feed->stream = NULL;
	kref_put(&s->refs, gs8_free_stream);
}

#endif
