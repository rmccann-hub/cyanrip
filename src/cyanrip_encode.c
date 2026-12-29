/*
 * This file is part of cyanrip.
 *
 * cyanrip is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * cyanrip is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with cyanrip; if not, write to the Free Software
 * Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA
 */

#include <time.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <strings.h>
#ifndef _WIN32
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libswresample/swresample.h>
#include <libavfilter/buffersink.h>
#include <libavfilter/buffersrc.h>
#include <libavutil/md5.h>
#include <libavutil/opt.h>
#include <libavutil/random_seed.h>

#include "fifo_frame.h"
#include "fifo_packet.h"
#include "cyanrip_encode.h"
#include "cyanrip_log.h"
#include "os_compat.h"

#if CONFIG_BIG_ENDIAN
#define AV_CODEC_ID_PCM_S16 AV_CODEC_ID_PCM_S16BE
#define AV_CODEC_ID_PCM_S32 AV_CODEC_ID_PCM_S32BE
#define AV_CODEC_ID_PCM_F64 AV_CODEC_ID_PCM_F64BE
#else
#define AV_CODEC_ID_PCM_S16 AV_CODEC_ID_PCM_S16LE
#define AV_CODEC_ID_PCM_S32 AV_CODEC_ID_PCM_S32LE
#define AV_CODEC_ID_PCM_F64 AV_CODEC_ID_PCM_F64LE
#endif


/* What a file is known again by: its size, and a sum of all of it. Not of its
 * ends alone, though that is where most formats keep their tags: FFmpeg
 * writes a FLAC's cover before them, and a cover is as large as it is. */
typedef struct crip_known {
    int64_t size;                   /* -1 where it could not be read */
    uint8_t sum[16];
} crip_known;

struct cyanrip_enc_ctx {
    cyanrip_ctx *ctx;
    AVBufferRef *fifo;
    pthread_t thread;
    int thread_started;
    AVFormatContext *avf;
    SwrContext *swr;
    AVCodecContext *out_avctx;
    atomic_int status;
    atomic_int quit;
    int audio_stream_index;
    cyanrip_track *t;

    AVStream *st_aud;
    AVStream *st_img;
    const cyanrip_out_fmt *cfmt;
    AVPacket *cover_art_pkt;
    char *path;
    AVCodecParameters *audio_par;   /* what each muxer's audio stream is given */

    /* With tags known only after the last track (ctx->separate_writeout), a
     * file is written once its track is ripped, with the tags known by then,
     * and again with all of them at the end. The packets are kept between. */
    int separate_writeout;
    AVBufferRef *packet_fifo;       /* for the next write */
    AVBufferRef *packets_kept;      /* for the one after it */
    int lock_ready;
    pthread_mutex_t lock;           /* of the next five */
    pthread_cond_t cond;
    int writes_asked;
    int first_over;                 /* the first write is done, or never will be */
    int no_more_writes;
    int tags_final;
    AVDictionary *tags;             /* the track's, when a write was last asked for */
    /* The encoder thread's, read once it has been joined */
    AVBPrint said;                  /* what it logged */
    int file_written;
    crip_known known;               /* that file, as the first write left it */
    int file_final;                 /* it was given the final tags */
    int final_failed;
};

typedef struct cyanrip_filt_ctx {
    /* Deemphasis, and HDCD decoding (not at once) */
    AVFilterGraph *graph;
    AVFilterContext *buffersink_ctx;
    AVFilterContext *buffersrc_ctx;
} cyanrip_filt_ctx;

struct cyanrip_dec_ctx {
    cyanrip_filt_ctx filt;
    cyanrip_filt_ctx peak;
    /* Running max |sample| in dBFS, measured directly, for the H6 cross-check
     * against ebur128's own figure, over the SAME frames ebur128 sees: the
     * ones the encoders receive. -INFINITY until a frame is seen. */
    double direct_sample_peak;
    /* The same scan over the frames built from the read buffer, before any
     * filter: the read-path witness. It equals direct_sample_peak when nothing
     * filters, and differs by design when de-emphasis or HDCD runs. */
    double input_sample_peak;
};

void cyanrip_print_codecs(void)
{
    for (int i = 0; i < CYANRIP_FORMATS_NB; i++) {
        const cyanrip_out_fmt *cfmt = &crip_fmt_info[i];
        int is_supported = 0;
        if (cfmt->codec == AV_CODEC_ID_NONE) {
            is_supported = avcodec_find_encoder(AV_CODEC_ID_PCM_S16) &&
                           avcodec_find_encoder(AV_CODEC_ID_PCM_S32) &&
                           avcodec_find_encoder(AV_CODEC_ID_PCM_F64);
        } else {
            is_supported = !!avcodec_find_encoder(cfmt->codec);
        }

        if (is_supported) {
            const char *str = cfmt->coverart_supported ? "\t(supports cover art)" : "";
            cyanrip_log(NULL, 0, "\t%s\tfolder: [%s]\textension: %s%s\n", cfmt->name, cfmt->folder_suffix, cfmt->ext, str);
        }
    }
}

static AVCodecContext *setup_out_avctx(cyanrip_ctx *ctx, AVFormatContext *avf,
                                       const AVCodec *codec, const cyanrip_out_fmt *cfmt,
                                       float bitrate, int decode_hdcd, int deemphasis);

static const AVCodec *crip_out_codec(const cyanrip_out_fmt *cfmt, int decode_hdcd)
{
    if (cfmt->codec == AV_CODEC_ID_NONE)
        return avcodec_find_encoder(decode_hdcd ? AV_CODEC_ID_PCM_S32 :
                                                  AV_CODEC_ID_PCM_S16);
    return avcodec_find_encoder(cfmt->codec);
}

/* FFmpeg's own words for a refusal. Its log is silenced for the whole run
 * (main() sets AV_LOG_QUIET), so they are taken here, while one option is
 * tried, rather than switched on for everything. The line is formatted with
 * no "[flac @ 0x...]" prefix: an address would make two runs' logs differ. */
static char crip_enc_refusal[512];

static void crip_enc_refusal_log(void *avcl, int lvl, const char *fmt, va_list vl)
{
    if (lvl > AV_LOG_ERROR)
        return;
    /* Every error line, joined: a bad value gets two, the parser's and the
     * option system's, and the second is the one that names the value. */
    char line[256];
    int print_prefix = 0;
    av_log_format_line2(avcl, lvl, fmt, vl, line, sizeof(line), &print_prefix);
    size_t n = strlen(line);
    while (n && (line[n - 1] == '\n' || line[n - 1] == ' '))
        line[--n] = '\0';
    if (!n)
        return;
    size_t have = strlen(crip_enc_refusal);
    snprintf(crip_enc_refusal + have, sizeof(crip_enc_refusal) - have, "%s%s",
             have ? "; " : "", line);
}

/* Opens cfmt's encoder as a rip would, with opts, and says whether it took
 * them: 0, or -1 having logged why, naming `what`. */
static int crip_try_encoder_options(const AVDictionary *opts, const cyanrip_out_fmt *cfmt,
                                    float bitrate, int decode_hdcd, const char *what)
{
    const AVCodec *codec = crip_out_codec(cfmt, decode_hdcd);
    AVCodecContext *avctx = codec ? setup_out_avctx(NULL, NULL, codec, cfmt, bitrate,
                                                    decode_hdcd, 0) : NULL;
    if (!avctx) {
        cyanrip_log(NULL, 0, "Unable to set up the %s encoder to try encoder options!\n",
                    cfmt->name);
        return -1;
    }

    AVDictionary *left = NULL;
    av_dict_copy(&left, opts, 0);
    crip_enc_refusal[0] = '\0';
    av_log_set_callback(crip_enc_refusal_log);
    int ret = avcodec_open2(avctx, codec, &left);
    av_log_set_callback(av_log_default_callback);

    const AVDictionaryEntry *e = av_dict_get(left, "", NULL, AV_DICT_IGNORE_SUFFIX);
    if (ret < 0)
        cyanrip_log(NULL, 0, "Encoder option %s refused by %s: %s\n", what, codec->name,
                    crip_enc_refusal[0] ? crip_enc_refusal : av_err2str(ret));
    else if (e)
        cyanrip_log(NULL, 0, "Encoder option %s refused by %s: it has no option \"%s\"\n",
                    what, codec->name, e->key);

    avcodec_free_context(&avctx);
    av_dict_free(&left);
    return (ret < 0 || e) ? -1 : 0;
}

int crip_check_encoder_options(const AVDictionary *opts, const enum cyanrip_output_formats *outputs,
                               int nb_outputs, float bitrate, int decode_hdcd)
{
    /* One key at a time first, so a refusal names the option it was for:
     * FFmpeg's words for a bad value ("Unable to parse option value") do not
     * always name the key. Then all of them together, as a rip passes them. */
    for (int i = 0; i < nb_outputs; i++) {
        const cyanrip_out_fmt *cfmt = &crip_fmt_info[outputs[i]];
        const AVDictionaryEntry *e = NULL;
        while ((e = av_dict_get(opts, "", e, AV_DICT_IGNORE_SUFFIX))) {
            AVDictionary *one = NULL;
            av_dict_set(&one, e->key, e->value, 0);
            char what[256];
            snprintf(what, sizeof(what), "\"%s=%s\"", e->key, e->value);
            int ret = crip_try_encoder_options(one, cfmt, bitrate, decode_hdcd, what);
            av_dict_free(&one);
            if (ret < 0)
                return ret;
        }
        if (av_dict_count(opts) > 1 &&
            crip_try_encoder_options(opts, cfmt, bitrate, decode_hdcd, "set") < 0)
            return -1;
    }
    return 0;
}

int cyanrip_validate_fmt(const char *fmt)
{
    for (int i = 0; i < CYANRIP_FORMATS_NB; i++) {
        const cyanrip_out_fmt *cfmt = &crip_fmt_info[i];
        if ((!strncasecmp(fmt, cfmt->name, strlen(fmt))) &&
            (strlen(fmt) == strlen(cfmt->name))) {

            if (cfmt->codec == AV_CODEC_ID_NONE) {
                if (avcodec_find_encoder(AV_CODEC_ID_PCM_S16) &&
                    avcodec_find_encoder(AV_CODEC_ID_PCM_S32) &&
                    avcodec_find_encoder(AV_CODEC_ID_PCM_F64))
                    return i;
            } else if (avcodec_find_encoder(cfmt->codec)) {
                return i;
            } else {
                cyanrip_log(NULL, 0, "Encoder for %s not compiled in ffmpeg!\n", cfmt->name);
                return -1;
            }
        }
    }
    return -1;
}

const char *cyanrip_fmt_desc(enum cyanrip_output_formats format)
{
    return format < CYANRIP_FORMATS_NB ? crip_fmt_info[format].name : NULL;
}

const char *cyanrip_fmt_folder(enum cyanrip_output_formats format)
{
    return format < CYANRIP_FORMATS_NB ? crip_fmt_info[format].folder_suffix : NULL;
}

/* The AVCodec.ch_layouts/sample_fmts/supported_samplerates fields were
 * replaced by avcodec_get_supported_config() in lavc 61.13.100 (FFmpeg 7.1)
 * and later removed. All lists remain terminated, so NULL still means
 * "supports anything". */
#if LIBAVCODEC_VERSION_INT >= AV_VERSION_INT(61, 13, 100)
static const void *codec_supported_config(const AVCodec *codec,
                                          enum AVCodecConfig config)
{
    const void *list = NULL;
    if (avcodec_get_supported_config(NULL, codec, config, 0, &list, NULL) < 0)
        return NULL;
    return list;
}
#define CODEC_CH_LAYOUTS(codec) \
    ((const AVChannelLayout *)codec_supported_config(codec, AV_CODEC_CONFIG_CHANNEL_LAYOUT))
#define CODEC_SAMPLE_FMTS(codec) \
    ((const enum AVSampleFormat *)codec_supported_config(codec, AV_CODEC_CONFIG_SAMPLE_FORMAT))
#define CODEC_SAMPLERATES(codec) \
    ((const int *)codec_supported_config(codec, AV_CODEC_CONFIG_SAMPLE_RATE))
#else
#define CODEC_CH_LAYOUTS(codec)  ((codec)->ch_layouts)
#define CODEC_SAMPLE_FMTS(codec) ((codec)->sample_fmts)
#define CODEC_SAMPLERATES(codec) ((codec)->supported_samplerates)
#endif

static AVChannelLayout pick_codec_channel_layout(const AVCodec *codec)
{
    int i = 0;
    int max_channels = 0;
    AVChannelLayout ilayout = AV_CHANNEL_LAYOUT_STEREO;
    int in_channels = ilayout.nb_channels;
    AVChannelLayout best_layout = { 0 };
    const AVChannelLayout *ch_layouts = CODEC_CH_LAYOUTS(codec);

    /* Supports anything */
    if (!ch_layouts)
        return ilayout;

    /* Try to match */
    while (1) {
        if (!ch_layouts[i].nb_channels)
            break;
        if (!av_channel_layout_compare(&ch_layouts[i], &ilayout))
            return ch_layouts[i];
        i++;
    }

    i = 0;

    /* Try to match channel counts */
    while (1) {
        if (!ch_layouts[i].nb_channels)
            break;
        int num = ch_layouts[i].nb_channels;
        if (num > max_channels) {
            max_channels = num;
            best_layout = ch_layouts[i];
        }
        if (num >= in_channels)
            return ch_layouts[i];
        i++;
    }

    /* Whatever */
    return best_layout;
}

static enum AVSampleFormat pick_codec_sample_fmt(const AVCodec *codec, int hdcd)
{
    int i = 0;
    int max_bps = 0;
    int ibps = hdcd ? 20 : 16;
    enum AVSampleFormat ifmt = hdcd ? AV_SAMPLE_FMT_S32 :
                                      AV_SAMPLE_FMT_S16;
    enum AVSampleFormat ifmt_p = hdcd ? AV_SAMPLE_FMT_S32P :
                                        AV_SAMPLE_FMT_S16P;
    enum AVSampleFormat max_bps_fmt = AV_SAMPLE_FMT_NONE;

    const enum AVSampleFormat *sample_fmts = CODEC_SAMPLE_FMTS(codec);

    ibps = ibps >> 3;

    /* Accepts anything */
    if (!sample_fmts)
        return ifmt;

    /* Try to match the input sample format first */
    while (1) {
        if (sample_fmts[i] == AV_SAMPLE_FMT_NONE)
            break;
        if (sample_fmts[i] == ifmt ||
            sample_fmts[i] == ifmt_p)
            return sample_fmts[i];
        i++;
    }

    i = 0;

    /* Try to match bits per sample */
    while (1) {
        if (sample_fmts[i] == -1)
            break;
        int bps = av_get_bytes_per_sample(sample_fmts[i]);
        if (bps > max_bps) {
            max_bps = bps;
            max_bps_fmt = sample_fmts[i];
        }
        if (bps == ibps)
            return sample_fmts[i];
        i++;
    }

    /* Return the best one */
    return max_bps_fmt;
}

static int pick_codec_sample_rate(const AVCodec *codec)
{
    int irate = 44100;
    int i = 0, ret = irate;
    const int *samplerates = CODEC_SAMPLERATES(codec);

    if (!samplerates)
        return irate;

    /* Go to the array terminator (0) */
    while (samplerates[++i] > 0);
    /* Alloc, copy and sort array upwards */
    int *tmp = av_malloc(i*sizeof(int));
    memcpy(tmp, samplerates, i*sizeof(int));
    qsort(tmp, i, sizeof(int), cmp_numbers);

    /* Pick lowest one above the input rate, otherwise just use the highest one */
    for (int j = 0; j < i; j++) {
        ret = tmp[j];
        if (ret >= irate)
            break;
    }

    av_free(tmp);

    return ret;
}

/* ctx and avf may be NULL: crip_check_encoder_options() sets an encoder up
 * this way before there is a context or a file, so that it is tried exactly
 * as a rip will open it. */
static AVCodecContext *setup_out_avctx(cyanrip_ctx *ctx, AVFormatContext *avf,
                                       const AVCodec *codec, const cyanrip_out_fmt *cfmt,
                                       float bitrate, int decode_hdcd, int deemphasis)
{
    AVCodecContext *avctx = avcodec_alloc_context3(codec);
    if (!avctx)
        return NULL;

    avctx->opaque                = ctx;
    avctx->bit_rate              = cfmt->lossless ? 0 : lrintf(bitrate*1000.0f);
    avctx->sample_fmt            = pick_codec_sample_fmt(codec, decode_hdcd);
    avctx->ch_layout             = pick_codec_channel_layout(codec);
    avctx->compression_level     = cfmt->compression_level;
    avctx->sample_rate           = pick_codec_sample_rate(codec);
    avctx->time_base             = (AVRational){ 1, avctx->sample_rate };
    avctx->strict_std_compliance = FF_COMPLIANCE_EXPERIMENTAL;

    if (cfmt->lossless && decode_hdcd)
        avctx->bits_per_raw_sample = FFMIN(24, av_get_bytes_per_sample(avctx->sample_fmt)*8);
    else if (cfmt->lossless)
        avctx->bits_per_raw_sample = 16;

    if (avf && (avf->oformat->flags & AVFMT_GLOBALHEADER))
        avctx->flags |= AV_CODEC_FLAG_GLOBAL_HEADER;

    return avctx;
}

static void cyanrip_free_filt_ctx(cyanrip_ctx *ctx, cyanrip_filt_ctx *filt_ctx, int capture)
{
    if (filt_ctx->graph) {
        /* libavfilter's loudness block goes to the log, and to a terminal
         * only through a pipe or with --consumer (our round 44 lap 3 S22) */
        if (capture) {
            cyanrip_log_hold_stdout(ctx, 1);
            cyanrip_set_av_log_capture(ctx, 1, AV_LOG_INFO);
        }
        avfilter_graph_free(&filt_ctx->graph);
        if (capture) {
            cyanrip_set_av_log_capture(ctx, 0, 0);
            cyanrip_log_hold_stdout(ctx, 0);
        }
    }
}

void cyanrip_free_dec_ctx(cyanrip_ctx *ctx, cyanrip_dec_ctx **s)
{
    if (!s || !*s)
        return;

    cyanrip_dec_ctx *dec_ctx = *s;

    cyanrip_free_filt_ctx(ctx, &dec_ctx->filt, 0);
    cyanrip_free_filt_ctx(ctx, &dec_ctx->peak, 0);

    av_freep(s);
}

static int init_filtering(cyanrip_ctx *ctx, cyanrip_filt_ctx *s,
                          int hdcd, int deemphasis, int peak)
{
    int ret = 0;
    AVFilterInOut *inputs = NULL;
    AVFilterInOut *outputs = NULL;

    s->graph = avfilter_graph_alloc();
    if (!s->graph)
        return AVERROR(ENOMEM);

    const AVFilter *abuffersrc  = avfilter_get_by_name("abuffer");

    char args[512];
    uint64_t layout = AV_CH_LAYOUT_STEREO;
    /* The loudness graphs take planar double, full scale 1.0, because what
     * they measure is what the encoders receive: S16 when nothing filters,
     * S32 from HDCD and planar double from de-emphasis alone. An album mixes
     * flagged and unflagged tracks, so one fixed format is what lets one album
     * graph see all of them (measure_frame()). */
    snprintf(args, sizeof(args),
            "time_base=%d/%d:sample_rate=%d:sample_fmt=%s:channel_layout=0x%"PRIx64,
             1, 44100, 44100,
             av_get_sample_fmt_name(peak ? AV_SAMPLE_FMT_DBLP : AV_SAMPLE_FMT_S16),
             layout);

    ret = avfilter_graph_create_filter(&s->buffersrc_ctx, abuffersrc, "in",
                                       args, NULL, s->graph);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error creating filter source: %s!\n", av_err2str(ret));
        goto fail;
    }

    if (!peak) {
        const AVFilter *abuffersink = avfilter_get_by_name("abuffersink");
        /* Options must be set between allocation and init, non-runtime
         * option changes on initialized objects are rejected */
        s->buffersink_ctx = avfilter_graph_alloc_filter(s->graph, abuffersink, "out");
        if (!s->buffersink_ctx) {
            ret = AVERROR(ENOMEM);
            cyanrip_log(ctx, 0, "Error creating filter sink: %s!\n", av_err2str(ret));
            goto fail;
        }

#if LIBAVFILTER_VERSION_INT >= AV_VERSION_INT(10, 6, 100)
        /* Buffersink switched to array-type options in lavfi 10.6.100
         * (FFmpeg 7.1); the int-list options were later removed */
        if (hdcd || deemphasis) {
            const enum AVSampleFormat out_sample_fmt = hdcd ? AV_SAMPLE_FMT_S32 :
                                                              AV_SAMPLE_FMT_DBLP;
            ret = av_opt_set_array(s->buffersink_ctx, "sample_formats",
                                   AV_OPT_SEARCH_CHILDREN, 0, 1,
                                   AV_OPT_TYPE_SAMPLE_FMT, &out_sample_fmt);
            if (ret < 0) {
                cyanrip_log(ctx, 0, "Error setting filter sample format: %s!\n", av_err2str(ret));
                goto fail;
            }
        }

        ret = av_opt_set(s->buffersink_ctx, "channel_layouts", "stereo",
                         AV_OPT_SEARCH_CHILDREN);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error setting filter channel layout: %s!\n", av_err2str(ret));
            goto fail;
        }

        const int out_sample_rate = 44100;
        ret = av_opt_set_array(s->buffersink_ctx, "samplerates",
                               AV_OPT_SEARCH_CHILDREN, 0, 1,
                               AV_OPT_TYPE_INT, &out_sample_rate);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error setting filter sample rate: %s!\n", av_err2str(ret));
            goto fail;
        }
#else
        static const enum AVSampleFormat out_sample_fmts_hdcd[] = { AV_SAMPLE_FMT_S32, -1 };
        static const enum AVSampleFormat out_sample_fmts_deemph[] = { AV_SAMPLE_FMT_DBLP, -1 };

        ret = av_opt_set_int_list(s->buffersink_ctx, "sample_fmts",
                                  hdcd ? out_sample_fmts_hdcd :
                                  deemphasis ? out_sample_fmts_deemph :
                                  NULL,
                                  -1, AV_OPT_SEARCH_CHILDREN);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error setting filter sample format: %s!\n", av_err2str(ret));
            goto fail;
        }

        ret = av_opt_set(s->buffersink_ctx, "ch_layouts", "stereo", AV_OPT_SEARCH_CHILDREN);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error setting filter channel layout: %s!\n", av_err2str(ret));
            goto fail;
        }

        static const int out_sample_rates[] = { 44100, -1 };
        ret = av_opt_set_int_list(s->buffersink_ctx, "sample_rates", out_sample_rates, -1,
                                  AV_OPT_SEARCH_CHILDREN);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error setting filter sample rate: %s!\n", av_err2str(ret));
            goto fail;
        }
#endif

        ret = avfilter_init_str(s->buffersink_ctx, NULL);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error initializing filter sink: %s!\n", av_err2str(ret));
            goto fail;
        }
    }

    outputs = avfilter_inout_alloc();
    if (!outputs) {
        ret = AVERROR(ENOMEM);
        goto fail;
    }
    outputs->name          = av_strdup("in");
    outputs->filter_ctx    = s->buffersrc_ctx;
    outputs->pad_idx       = 0;
    outputs->next          = NULL;

    if (!peak) {
        inputs = avfilter_inout_alloc();
        if (!inputs) {
            ret = AVERROR(ENOMEM);
            goto fail;
        }
        inputs->name          = av_strdup("out");
        inputs->filter_ctx    = s->buffersink_ctx;
        inputs->pad_idx       = 0;
        inputs->next          = NULL;
    }

    /* COMPOSED, NOT SELECTED, and that is the whole fix. This was a ternary
     * cascade, so `-H` on a pre-emphasised disc -- or `-H -E` on any disc --
     * silently dropped de-emphasis: hdcd matched first and aemphasis was never
     * reached. Nothing said so. The log went on printing "(deemphasis
     * applied)" and the cue went on omitting FLAGS PRE, both reading the
     * SETTING, so audio, log and cue were self-consistently wrong and no
     * artifact carried a trace of it. Round 15 lap 14 §5 item 2.
     *
     * ORDER IS NOT ARBITRARY: hdcd runs first. Its control code is carried in
     * the low bits of the 16-bit samples, so any filter placed ahead of it
     * alters the very thing it decodes. De-emphasis is a correction to the
     * reconstructed signal and belongs after.
     *
     * The peak graph is separate, and always alone on its own graph -- it is
     * built by its own init_filtering() call with hdcd and deemphasis both 0,
     * so it can never be composed with these and is kept in its own branch
     * rather than appended. */
    char filter_desc[128];
    filter_desc[0] = '\0';

    if (peak) {
        av_strlcpy(filter_desc, "ebur128=peak=true+sample,anullsink",
                   sizeof(filter_desc));
    } else if (hdcd && deemphasis) {
        /* THE TWO BRIDGES ARE NOT DECORATION, and the reason is measured
         * rather than assumed. libavfilter's hdcd filter calls
         * avfilter_graph_set_auto_convert(AVFILTER_AUTO_CONVERT_NONE) in its
         * own init -- it must see the exact samples off the disc, because the
         * control code it decodes lives in their low bits -- and that setting
         * is GRAPH-WIDE. So the format conversion lavfi would normally insert
         * for us is switched off everywhere, and the plain chain
         * "hdcd,aemphasis=type=cd" fails to configure with:
         *
         *   The filters 'Parsed_aemphasis_1' and 'out' do not have a common
         *   format and automatic conversion is disabled.
         *
         * aformat does not fix it: aformat only CONSTRAINS a link's format
         * list and relies on the same auto-inserted converter. aresample
         * converts, so it is what goes in. Both were tried against libavfilter
         * directly before either was written here.
         *
         * hdcd emits s32, aemphasis works in dblp, and the sink asks for s32
         * because the encoder is configured for HDCD's 20 bits. */
        av_strlcpy(filter_desc,
                   "hdcd,aresample=osf=dblp,aemphasis=type=cd,aresample=osf=s32",
                   sizeof(filter_desc));
    } else if (hdcd) {
        av_strlcpy(filter_desc, "hdcd", sizeof(filter_desc));
    } else if (deemphasis) {
        av_strlcpy(filter_desc, "aemphasis=type=cd", sizeof(filter_desc));
    }

    ret = avfilter_graph_parse_ptr(s->graph,
                                   filter_desc[0] ? filter_desc : NULL,
                                   &inputs, &outputs, NULL);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error parsing filter graph: %s!\n", av_err2str(ret));
        goto fail;
    }

    ret = avfilter_graph_config(s->graph, NULL);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error configuring filter graph: %s!\n", av_err2str(ret));
        goto fail;
    }

    return 0;

fail:
    avfilter_inout_free(&inputs);
    avfilter_inout_free(&outputs);

    return ret;
}

int cyanrip_create_dec_ctx(cyanrip_ctx *ctx, cyanrip_dec_ctx **s,
                           cyanrip_track *t)
{
    int ret = 0;

    cyanrip_dec_ctx *dec_ctx = av_mallocz(sizeof(*dec_ctx));
    if (dec_ctx)
        dec_ctx->direct_sample_peak = dec_ctx->input_sample_peak = -INFINITY;
    if (!dec_ctx)
        return AVERROR(ENOMEM);

    if (ctx->settings.decode_hdcd || crip_deemphasis_active(ctx, t)) {
        ret = init_filtering(ctx, &dec_ctx->filt,
                             ctx->settings.decode_hdcd,
                             crip_deemphasis_active(ctx, t),
                             0);
        if (ret < 0)
            goto fail;
    }

    ret = init_filtering(ctx, &dec_ctx->peak, 0, 0, 1);
    if (ret < 0)
        goto fail;

    *s = dec_ctx;

    return 0;

fail:
    cyanrip_free_dec_ctx(ctx, &dec_ctx);
    return ret;
}

static int push_frame_to_encs(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
                              int num_enc, AVFrame *frame)
{
    int ret;

    for (int i = 0; i < num_enc; i++) {
        int status = atomic_load(&enc_ctx[i]->status);
        if (status < 0) {
            /* The read stops on this encoder's own failure, which the
             * collection loop counts once when it joins it (US-41) */
            enc_ctx[i]->t->encoder_stopped_read = 1;
            return status;
        }

        ret = cr_frame_fifo_push(enc_ctx[i]->fifo, frame);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error pushing frame to FIFO: %s!\n", av_err2str(ret));
            return ret;
        }
    }

    return 0;
}

/* Max |sample| over a frame, as a linear ratio of full scale, or -1 if the
 * frame's format is not one we can read directly.
 *
 * Measured on the *same frames* that go into the ebur128 filter, so that it and
 * ebur128's own sample peak are one measurement by two methods. Those are the
 * frames the encoders receive (measure_frame()). This comment used to say they
 * were chosen "rather than ... the bytes off the disc", and they WERE the bytes
 * off the disc: ebur128 was fed the frame before the de-emphasis and HDCD
 * graph, so every figure in the log and every REPLAYGAIN_* tag described audio
 * that was not in the file whenever a filter ran (docs/KNOWN-ISSUES.md). */
static double frame_abs_peak(const AVFrame *frame)
{
    if (!frame || frame->nb_samples <= 0)
        return -1.0;

    const int ch = frame->ch_layout.nb_channels;
    int64_t peak = 0;

    if (frame->format == AV_SAMPLE_FMT_DBLP) {
        double dpeak = 0.0;
        for (int c = 0; c < ch; c++) {
            const double *p = (const double *)frame->extended_data[c];
            for (int i = 0; i < frame->nb_samples; i++)
                dpeak = FFMAX(dpeak, fabs(p[i]));
        }
        return dpeak;
    }

    if (frame->format == AV_SAMPLE_FMT_S16) {
        const int16_t *p = (const int16_t *)frame->data[0];
        const int64_t n = (int64_t)frame->nb_samples * ch;
        for (int64_t i = 0; i < n; i++) {
            int64_t v = p[i] < 0 ? -(int64_t)p[i] : p[i];
            if (v > peak)
                peak = v;
        }
        return (double)peak / 32768.0;
    } else if (frame->format == AV_SAMPLE_FMT_S32) {
        const int32_t *p = (const int32_t *)frame->data[0];
        const int64_t n = (int64_t)frame->nb_samples * ch;
        for (int64_t i = 0; i < n; i++) {
            int64_t v = p[i] < 0 ? -(int64_t)p[i] : p[i];
            if (v > peak)
                peak = v;
        }
        return (double)peak / 2147483648.0;
    }

    /* Anything else: say we could not measure rather than guess a layout. */
    return -1.0;
}

static void note_direct_peak(double *dst, const AVFrame *frame)
{
    const double lin = frame_abs_peak(frame);
    if (lin <= 0.0)
        return;
    const double db = 20.0 * log10(lin);
    if (db > *dst)
        *dst = db;
}

/* A copy of `in` in planar double, full scale 1.0, the one format both
 * loudness graphs take. S16 and S32 are scaled by 2^-15 and 2^-31, which is
 * exact and is what libavfilter's own conversion to ebur128's double input
 * does, so an unfiltered rip measures what it measured before. NULL on
 * allocation failure or a format no encoder is fed. */
static AVFrame *frame_as_dblp(const AVFrame *in)
{
    if (in->format != AV_SAMPLE_FMT_S16 && in->format != AV_SAMPLE_FMT_S32 &&
        in->format != AV_SAMPLE_FMT_DBLP)
        return NULL;
    AVFrame *out = av_frame_alloc();
    if (!out)
        return NULL;
    out->format = AV_SAMPLE_FMT_DBLP;
    out->nb_samples = in->nb_samples;
    out->sample_rate = in->sample_rate;
    out->pts = in->pts;
    if (av_channel_layout_copy(&out->ch_layout, &in->ch_layout) < 0 ||
        av_frame_get_buffer(out, 0) < 0) {
        av_frame_free(&out);
        return NULL;
    }
    const int ch = in->ch_layout.nb_channels;
    for (int c = 0; c < ch; c++) {
        double *d = (double *)out->extended_data[c];
        for (int i = 0; i < in->nb_samples; i++) {
            if (in->format == AV_SAMPLE_FMT_S16)
                d[i] = ((const int16_t *)in->data[0])[i*ch + c] / 32768.0;
            else if (in->format == AV_SAMPLE_FMT_S32)
                d[i] = ((const int32_t *)in->data[0])[i*ch + c] / 2147483648.0;
            else
                d[i] = ((const double *)in->extended_data[c])[i];
        }
    }
    return out;
}

/* Measure a frame the encoders are about to receive, or end the track's
 * measurement when `frame` is NULL.
 *
 * THE LOUDNESS FIGURES DESCRIBE THE DELIVERED AUDIO, and until this they did
 * not. ebur128 and the direct scan were fed the frame built from the read
 * buffer, and the de-emphasis and HDCD graph ran downstream of them on the way
 * to the encoders only, so the sample and true peak lines, both R128 figures,
 * the album rows and every REPLAYGAIN_* tag written into the file described
 * the audio before the filter. Found in the 2026-09-22 session's P3 section
 * (-H -E and -H -W gave four streams and one set of numbers), and fixed for
 * .20. The checksums stay on the read buffer, where EAC and AccurateRip define
 * them. */
static int measure_frame(cyanrip_ctx *ctx, cyanrip_dec_ctx *dec_ctx,
                         AVFrame *frame, int calc_global_peak)
{
    AVFrame *m = NULL;
    int ret;

    if (frame) {
        m = frame_as_dblp(frame);
        if (!m) {
            cyanrip_log(ctx, 0, "Error filtering frame: %s!\n",
                        av_err2str(AVERROR(ENOMEM)));
            return AVERROR(ENOMEM);
        }
        note_direct_peak(&dec_ctx->direct_sample_peak, m);
        if (calc_global_peak && ctx->peak_ctx)
            note_direct_peak(&ctx->peak_ctx->direct_sample_peak, m);
    }

    ret = av_buffersrc_add_frame_flags(dec_ctx->peak.buffersrc_ctx, m,
                                       AV_BUFFERSRC_FLAG_NO_CHECK_FORMAT |
                                       AV_BUFFERSRC_FLAG_KEEP_REF | AV_BUFFERSRC_FLAG_PUSH);
    if (ret >= 0 && m && calc_global_peak)
        ret = av_buffersrc_add_frame_flags(ctx->peak_ctx->peak.buffersrc_ctx, m,
                                           AV_BUFFERSRC_FLAG_NO_CHECK_FORMAT |
                                           AV_BUFFERSRC_FLAG_KEEP_REF | AV_BUFFERSRC_FLAG_PUSH);
    if (ret < 0)
        cyanrip_log(ctx, 0, "Error filtering frame: %s!\n", av_err2str(ret));
    av_frame_free(&m);
    return ret;
}

static int filter_frame(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
                        int num_enc, cyanrip_dec_ctx *dec_ctx, AVFrame *frame,
                        int calc_global_peak)
{
    int ret = 0, drained;
    AVFrame *dec_frame = NULL;

    /* The read-path witness, on the frame built from the read buffer. */
    note_direct_peak(&dec_ctx->input_sample_peak, frame);

    if (!dec_ctx->filt.buffersrc_ctx) {
        ret = measure_frame(ctx, dec_ctx, frame, calc_global_peak);
        if (ret < 0)
            return ret;
        return push_frame_to_encs(ctx, enc_ctx, num_enc, frame);
    }

    ret = av_buffersrc_add_frame_flags(dec_ctx->filt.buffersrc_ctx, frame,
                                       AV_BUFFERSRC_FLAG_NO_CHECK_FORMAT |
                                       AV_BUFFERSRC_FLAG_KEEP_REF);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error filtering frame: %s!\n", av_err2str(ret));
        goto fail;
    }

request:
    drained = 0;
    ret = avfilter_graph_request_oldest(dec_ctx->filt.graph);
    if (ret == AVERROR_EOF) {
        ret = measure_frame(ctx, dec_ctx, NULL, 0);
        if (ret < 0)
            goto fail;
        return push_frame_to_encs(ctx, enc_ctx, num_enc, NULL);
    } else if (ret < 0) {
        cyanrip_log(ctx, 0, "Error filtering frame: %s!\n", av_err2str(ret));
        goto fail;
    }

    while (1) {
        dec_frame = av_frame_alloc();
        if (!dec_frame) {
            ret = AVERROR(ENOMEM);
            goto fail;
        }

        ret = av_buffersink_get_frame_flags(dec_ctx->filt.buffersink_ctx, dec_frame,
                                            AV_BUFFERSINK_FLAG_NO_REQUEST);
        if (ret == AVERROR(EAGAIN)) {
            av_frame_free(&dec_frame);
            ret = 0;
            break;
        } else if (ret == AVERROR_EOF) {
            av_frame_free(&dec_frame);
            ret = measure_frame(ctx, dec_ctx, NULL, 0);
            if (ret < 0)
                goto fail;
            return push_frame_to_encs(ctx, enc_ctx, num_enc, NULL);
        } else if (ret < 0) {
            cyanrip_log(ctx, 0, "Error filtering frame: %s!\n", av_err2str(ret));
            goto fail;
        }

        ret = measure_frame(ctx, dec_ctx, dec_frame, calc_global_peak);
        if (ret < 0) {
            av_frame_free(&dec_frame);
            goto fail;
        }
        push_frame_to_encs(ctx, enc_ctx, num_enc, dec_frame);
        av_frame_free(&dec_frame);
        drained = 1;
    }

    /* The end of a track that the filter graph has not reported as EOF: it is
     * asked again for as long as it gives a frame, and then the track ends
     * all the same, its measurement and its encoders both. The encoders were
     * not told here until 2026-12-28, but when the rip ended; and from US-102
     * the last step waits for each file first, so a graph that answered so
     * would have hung the rip. FFmpeg 6.1.1's says EOF at once. */
    if (!frame) {
        if (drained)
            goto request;
        ret = measure_frame(ctx, dec_ctx, NULL, 0);
        if (ret >= 0)
            ret = push_frame_to_encs(ctx, enc_ctx, num_enc, NULL);
    }

fail:
    return ret;
}

int cyanrip_send_pcm_to_encoders(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
                                 int num_enc, cyanrip_dec_ctx *dec_ctx,
                                 const uint8_t *data, int bytes,
                                 int calc_global_peak)
{
    int ret = 0;
    AVFrame *frame = NULL;

    if (!data && !bytes)
        goto send;
    else if (!bytes)
        return 0;

    frame = av_frame_alloc();
    if (!frame) {
        cyanrip_log(ctx, 0, "Error allocating frame!\n");
        ret = AVERROR(ENOMEM);
        goto fail;
    }

    frame->sample_rate = 44100;
    frame->nb_samples = bytes >> 2;
    frame->ch_layout = (AVChannelLayout)AV_CHANNEL_LAYOUT_STEREO;
    frame->format = AV_SAMPLE_FMT_S16;

    ret = av_frame_get_buffer(frame, 0);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error allocating frame: %s!\n", av_err2str(ret));
        goto fail;
    }

    memcpy(frame->data[0], data, bytes);

send:
    ret = filter_frame(ctx, enc_ctx, num_enc, dec_ctx, frame, calc_global_peak);
fail:
    av_frame_free(&frame);
    return ret;
}

void cyanrip_immediate_stop_encoding(cyanrip_ctx *ctx, cyanrip_track *t)
{
    for (int i = 0; i < ctx->settings.outputs_num; i++) {
        cyanrip_enc_ctx *s = t->enc_ctx[i];
        if (s)
            atomic_store(&s->quit, 1);
    }
}

int cyanrip_finalize_encoding(cyanrip_ctx *ctx, cyanrip_track *t)
{
    AVFilterContext *filt_ctx = t->dec_ctx->peak.graph->filters[1];

    av_opt_get_double(filt_ctx, "integrated", AV_OPT_SEARCH_CHILDREN, &t->ebu_integrated);
    av_opt_get_double(filt_ctx, "range", AV_OPT_SEARCH_CHILDREN, &t->ebu_range);
    av_opt_get_double(filt_ctx, "lra_low", AV_OPT_SEARCH_CHILDREN, &t->ebu_lra_low);
    av_opt_get_double(filt_ctx, "lra_high", AV_OPT_SEARCH_CHILDREN, &t->ebu_lra_high);
    av_opt_get_double(filt_ctx, "sample_peak", AV_OPT_SEARCH_CHILDREN, &t->ebu_sample_peak);
    av_opt_get_double(filt_ctx, "true_peak", AV_OPT_SEARCH_CHILDREN, &t->ebu_true_peak);
    t->direct_sample_peak = t->dec_ctx->direct_sample_peak;
    t->input_sample_peak = t->dec_ctx->input_sample_peak;

    cyanrip_free_filt_ctx(ctx, &t->dec_ctx->peak, 1);
    if (ctx->settings.decode_hdcd)
        cyanrip_log(ctx, 0, "\n  ");
    else
        cyanrip_log(ctx, 0, "\n");
    cyanrip_free_filt_ctx(ctx, &t->dec_ctx->filt, ctx->settings.decode_hdcd);

    return 0;
}

int cyanrip_initialize_ebur128(cyanrip_ctx *ctx)
{
    int ret = 0;

    cyanrip_dec_ctx *dec_ctx = av_mallocz(sizeof(*dec_ctx));
    if (dec_ctx)
        dec_ctx->direct_sample_peak = dec_ctx->input_sample_peak = -INFINITY;
    if (!dec_ctx)
        return AVERROR(ENOMEM);
    ctx->peak_ctx = dec_ctx;

    ret = init_filtering(ctx, &dec_ctx->peak, 0, 0, 1);
    if (ret < 0)
        goto fail;

    return 0;

fail:
    cyanrip_finalize_ebur128(ctx, 0);
    return ret;
}

/* Whether any audio track's read finished, which is what the album rows
 * measure: audio_ripped is set beside tracks_completed, at the one place an
 * audio track's read is finished and encoded. */
int crip_audio_track_finished(const cyanrip_ctx *ctx)
{
    for (int i = 0; i < ctx->nb_tracks; i++)
        if (!ctx->tracks[i].track_is_data && ctx->tracks[i].audio_ripped)
            return 1;
    return 0;
}

int cyanrip_finalize_ebur128(cyanrip_ctx *ctx, int log)
{
    cyanrip_dec_ctx *dec_ctx = ctx->peak_ctx;

    /* NO AUDIO TRACK FINISHED, SO THE ALBUM HAS NO MEASUREMENT. UX F7: the
     * rows printed what the filter held whatever was fed, so a rip
     * interrupted under -Z before anything reached it said `-70.0 LUFS` and
     * peaks of 0.0 dBFS (our round 42 lap 1 S22), and one interrupted after
     * a partial read measured audio no finished track carries. Neither
     * `Album Loudness` nor libavfilter's block prints, since Platterpus fills
     * an unclaimed row from that block; the four rows say why there is no
     * value, at column 0 as before (our round 43 lap 1 S10, Platterpus's
     * round 42 lap 2 S13). The graph is freed without capturing its block. */
    if (log && !crip_audio_track_finished(ctx)) {
        if (ctx->peak_ctx)
            cyanrip_free_filt_ctx(ctx, &ctx->peak_ctx->peak, 0);
        av_freep(&ctx->peak_ctx);
        cyanrip_log(ctx, 0, "Album integrated loudness (R128): unknown (no audio track finished)\n");
        cyanrip_log(ctx, 0, "Album loudness range (R128):      unknown (no audio track finished)\n");
        cyanrip_log(ctx, 0, "Album sample peak level:          unknown (no audio track finished)\n");
        cyanrip_log(ctx, 0, "Album true peak level:            unknown (no audio track finished)\n");
        return 0;
    }

    if (!log)
        goto end;

    AVFilterContext *filt_ctx = dec_ctx->peak.graph->filters[1];

    int ret = av_buffersrc_add_frame_flags(dec_ctx->peak.buffersrc_ctx, NULL,
                                           AV_BUFFERSRC_FLAG_NO_CHECK_FORMAT |
                                           AV_BUFFERSRC_FLAG_KEEP_REF | AV_BUFFERSRC_FLAG_PUSH);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Error filtering frame: %s!\n", av_err2str(ret));
        cyanrip_free_filt_ctx(ctx, &dec_ctx->peak, 0);
        av_freep(&ctx->peak_ctx);
        return ret;
    }

    av_opt_get_double(filt_ctx, "integrated", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_integrated);
    av_opt_get_double(filt_ctx, "range", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_range);
    av_opt_get_double(filt_ctx, "lra_low", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_lra_low);
    av_opt_get_double(filt_ctx, "lra_high", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_lra_high);
    av_opt_get_double(filt_ctx, "sample_peak", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_sample_peak);
    av_opt_get_double(filt_ctx, "true_peak", AV_OPT_SEARCH_CHILDREN, &ctx->ebu_true_peak);
    ctx->direct_sample_peak = ctx->peak_ctx->direct_sample_peak;

    cyanrip_log(ctx, 0, "Album Loudness ");

end:
    if (ctx->peak_ctx) {
        cyanrip_free_filt_ctx(ctx, &ctx->peak_ctx->peak, log);
        if (log) {
            cyanrip_log(ctx, 0, "\n");

            /* Owned album rows, in our own wording, beside the block above.
             *
             * Only the two words `Album Loudness` are ours -- the ` Summary:`
             * tail and every value under it are libavfilter's ebur128 output,
             * which the contract already marks as wording that moves when
             * FFmpeg does. So at album level a consumer had nothing stable to
             * key on and no version signal to branch on: one FFmpeg release
             * could empty the whole block silently. The per-track rows got
             * this treatment in round 6 §C4 and the album ones never did.
             * Platterpus asked for it (2026-08-14 hand-off §1), having tried
             * three ways to derive it downstream -- integrated loudness and
             * LRA are gated whole-programme measures and are not any function
             * of the per-track values, so they are genuinely irrecoverable
             * anywhere but here.
             *
             * The `(R128)` qualifier is load-bearing for the reason it was
             * per-track: unqualified, `Album integrated loudness:` would
             * collide with libavfilter's own unqualified heading in the same
             * log. */
            cyanrip_log(ctx, 0, "Album integrated loudness (R128): %.1f LUFS\n",
                        ctx->ebu_integrated);
            cyanrip_log(ctx, 0, "Album loudness range (R128):      %.1f LU (%.1f to %.1f LUFS)\n",
                        ctx->ebu_range, ctx->ebu_lra_low, ctx->ebu_lra_high);
            cyanrip_log(ctx, 0, "Album sample peak level:          %.1f dBFS\n",
                        ctx->ebu_sample_peak);
            cyanrip_log(ctx, 0, "Album true peak level:            %.1f dBFS\n",
                        ctx->ebu_true_peak);
        }
    }

    av_freep(&ctx->peak_ctx);

    return 0;
}

static SwrContext *setup_init_swr(cyanrip_ctx *ctx, AVCodecContext *out_avctx,
                                  int hdcd, int deemphasis)
{
    SwrContext *swr = swr_alloc();
    if (!swr) {
        cyanrip_log(ctx, 0, "Could not alloc swr context!\n");
        return NULL;
    }

    AVChannelLayout ichl = (AVChannelLayout)AV_CHANNEL_LAYOUT_STEREO;
    enum AVSampleFormat in_sample_fmt = hdcd ? AV_SAMPLE_FMT_S32 :
                                        (deemphasis ? AV_SAMPLE_FMT_DBLP :
                                                      AV_SAMPLE_FMT_S16);

    av_opt_set_int       (swr, "in_sample_rate",  44100,                  0);
    av_opt_set_chlayout  (swr, "in_chlayout",     &ichl,                  0);
    av_opt_set_sample_fmt(swr, "in_sample_fmt",   in_sample_fmt,          0);

    av_opt_set_int       (swr, "out_sample_rate", out_avctx->sample_rate, 0);
    av_opt_set_chlayout  (swr, "out_chlayout",    &out_avctx->ch_layout,  0);
    av_opt_set_sample_fmt(swr, "out_sample_fmt",  out_avctx->sample_fmt,  0);

    if (swr_init(swr) < 0) {
        cyanrip_log(ctx, 0, "Could not init swr context!\n");
        swr_free(&swr);
        return NULL;
    }

    return swr;
}

static int64_t get_next_audio_pts(cyanrip_enc_ctx *ctx, AVFrame *in)
{
    const int64_t m = (int64_t)44100 * ctx->out_avctx->sample_rate;
    const int64_t b = (int64_t)ctx->out_avctx->time_base.num * m;
    const int64_t c = ctx->out_avctx->time_base.den;
    const int64_t in_pts = in ? in->pts : AV_NOPTS_VALUE;

    int64_t npts = in_pts == AV_NOPTS_VALUE ? AV_NOPTS_VALUE : av_rescale(in_pts, b, c);

    npts = swr_next_pts(ctx->swr, npts);

    int64_t out_pts = av_rescale(npts, c, b);

    return out_pts;
}

static int audio_process_frame(cyanrip_enc_ctx *ctx, AVFrame **input, int flush)
{
    int ret;
    int frame_size = ctx->out_avctx->frame_size;

    int64_t resampled_frame_pts = get_next_audio_pts(ctx, *input);

    /* Resample the frame, can be NULL */
    ret = swr_convert_frame(ctx->swr, NULL, *input);

    av_frame_free(input);

    if (ret < 0) {
        av_log(ctx, AV_LOG_ERROR, "Error pushing audio for resampling: %s!\n", av_err2str(ret));
        return ret;
    }

    /* Not enough output samples to get a frame */
    if (!flush) {
        int out_samples = swr_get_out_samples(ctx->swr, 0);
        if (!frame_size && out_samples)
            frame_size = out_samples;
        else if (!out_samples || ((frame_size) && (out_samples < frame_size)))
            return AVERROR(EAGAIN);
    } else if (!frame_size && ctx->swr) {
        frame_size = swr_get_out_samples(ctx->swr, 0);
        if (!frame_size)
            return 0;
    }

    if (flush && !ctx->swr)
        return 0;

    AVFrame *out_frame = NULL;
    if (!(out_frame = av_frame_alloc())) {
        av_log(ctx, AV_LOG_ERROR, "Error allocating frame!\n");
        return AVERROR(ENOMEM);
    }

    out_frame->format                = ctx->out_avctx->sample_fmt;
    out_frame->ch_layout             = ctx->out_avctx->ch_layout;
    out_frame->sample_rate           = ctx->out_avctx->sample_rate;
    out_frame->pts                   = resampled_frame_pts;

    /* SWR sets this field to whatever it can output if it can't this much */
    out_frame->nb_samples            = frame_size;

    /* Get frame buffer */
    ret = av_frame_get_buffer(out_frame, 0);
    if (ret < 0) {
        av_log(ctx, AV_LOG_ERROR, "Error allocating frame: %s!\n", av_err2str(ret));
        av_frame_free(&out_frame);
        return ret;
    }

    /* Resample */
    ret = swr_convert_frame(ctx->swr, out_frame, NULL);
    if (ret < 0) {
        av_log(ctx, AV_LOG_ERROR, "Error pulling resampled audio: %s!\n", av_err2str(ret));
        av_frame_free(&out_frame);
        return ret;
    }

    /* swr has been drained */
    if (!out_frame->nb_samples) {
        av_frame_free(&out_frame);
        swr_free(&ctx->swr);
    }

    *input = out_frame;

    return 0;
}

/* Wait until an encoder has done all it will. What it said waits for
 * cyanrip_end_track_encoding(): with every encoder waited for first, nothing
 * is writing to the disk while the log's last block is, and a full disk has
 * by then been given back what a failed file took. */
void cyanrip_wait_track_encoding(cyanrip_enc_ctx *ctx)
{
    if (!ctx)
        return;

    /* A file nothing asked for yet, of a track whose read stopped, is written
     * with what was read of it and the tags it has. */
    if (ctx->lock_ready) {
        pthread_mutex_lock(&ctx->lock);
        if (!ctx->writes_asked)
            av_dict_copy(&ctx->tags, ctx->t->meta, 0);
        ctx->no_more_writes = 1;
        pthread_cond_broadcast(&ctx->cond);
        pthread_mutex_unlock(&ctx->lock);
    }

    /* Send EOF, needed in case we haven't sent it yet and the user cancels. */
    cr_frame_fifo_push(ctx->fifo, NULL);
    if (ctx->thread_started)
        pthread_join(ctx->thread, NULL);
    ctx->thread_started = 0;
}

int cyanrip_end_track_encoding(cyanrip_enc_ctx **s)
{
    cyanrip_enc_ctx *ctx;
    if (!s || !*s)
        return 0;

    ctx = *s;
    cyanrip_wait_track_encoding(ctx);

    if (ctx->lock_ready) {
        pthread_cond_destroy(&ctx->cond);
        pthread_mutex_destroy(&ctx->lock);
    }

    cyanrip_log_held(ctx->ctx, &ctx->said);
    av_bprint_finalize(&ctx->said, NULL);
    if (ctx->cfmt->any_tag) {
        ctx->t->files_written += ctx->file_written;
        ctx->t->files_final += ctx->file_final;
    } else {
        ctx->t->files_untaggable += ctx->file_written;
    }
    ctx->t->final_failures += ctx->final_failed;

    swr_free(&ctx->swr);

    avcodec_free_context(&ctx->out_avctx);

    /* With nothing to add at the end, under -K, the file is closed here. A
     * network drive may say only then that what was written is lost. */
    if (ctx->avf) {
        const int ret = avio_closep(&ctx->avf->pb);
        if (ret < 0 && ctx->status >= 0 && !atomic_load(&ctx->quit)) {
            cyanrip_log(ctx->ctx, 0, "Error writing to file: %s!\n", av_err2str(ret));
            atomic_store(&ctx->status, ret);
        }
    }
    avformat_free_context(ctx->avf);

    av_buffer_unref(&ctx->fifo);
    av_buffer_unref(&ctx->packet_fifo);
    av_buffer_unref(&ctx->packets_kept);
    av_packet_free(&ctx->cover_art_pkt);
    avcodec_parameters_free(&ctx->audio_par);
    av_dict_free(&ctx->tags);
    av_free(ctx->path);

    atomic_store(&ctx->quit, 0);

    int status = ctx->status;
    av_freep(s);
    return status;
}

static int open_output(cyanrip_ctx *ctx, cyanrip_enc_ctx *s, const AVDictionary *tags)
{
    int ret;

    /* Add metadata, as it is written: keys in capitals (utils.h) */
    ret = crip_output_tags(&s->avf->metadata, tags);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Couldn't set metadata: %s!\n", av_err2str(ret));
        goto fail;
    }

    /* ID3 has no frame for the fingerprint, it goes in a TXXX frame, under
     * the description Picard reads it from */
    const char *fingerprint = dict_get(s->avf->metadata, "acoustid_fingerprint");
    if (fingerprint && s->cfmt->codec == AV_CODEC_ID_MP3) {
        av_dict_set(&s->avf->metadata, "Acoustid Fingerprint", fingerprint, 0);
        av_dict_set(&s->avf->metadata, "acoustid_fingerprint", NULL, 0);
    }

    /* Write header */
    ret = avformat_write_header(s->avf, NULL);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Couldn't write header: %s!\n", av_err2str(ret));
        goto fail;
    }

    /* Mux cover image */
    if (s->cover_art_pkt) {
        AVPacket *pkt = av_packet_clone(s->cover_art_pkt);
        if (!pkt) {
            ret = AVERROR(ENOMEM);
            cyanrip_log(ctx, 0, "Error writing picture packet: %s!\n", av_err2str(ret));
            goto fail;
        }
        pkt->stream_index = s->st_img->index;
        ret = av_interleaved_write_frame(s->avf, pkt);
        av_packet_free(&pkt);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Error writing picture packet: %s!\n", av_err2str(ret));
            goto fail;
        }
    }

fail:
    return ret;
}

/* A muxer for one of this encoder's outputs, writing to `path`: its audio
 * stream, and the cover if the output holds one. A file written twice needs
 * two, since a muxer writes one file. */
static int crip_open_muxer(cyanrip_ctx *ctx, cyanrip_enc_ctx *s, const char *path)
{
    int ret;
    const cyanrip_out_fmt *cfmt = s->cfmt;
    cyanrip_track *t = s->t;

    /* Filename with protocol override */
    char *ffpath = cr_ffmpeg_file_path(path);

    /* lavf init; raw PCM needs the muxer matching the emitted codec */
    const char *lavf_name = cfmt->lavf_name;
    if (cfmt->codec == AV_CODEC_ID_NONE && ctx->settings.decode_hdcd)
        lavf_name = CONFIG_BIG_ENDIAN ? "s32be" : "s32le";
    ret = avformat_alloc_output_context2(&s->avf, NULL, lavf_name, ffpath);
    av_free(ffpath);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Unable to init lavf context: %s!\n", av_err2str(ret));
        return ret;
    }

    s->st_aud = avformat_new_stream(s->avf, NULL);
    if (!s->st_aud) {
        cyanrip_log(ctx, 0, "Unable to alloc stream!\n");
        return AVERROR(ENOMEM);
    }

    /* Cover image init */
    CRIPArt *art = &t->art;
    if (!art->pkt) {
        int i;
        for (i = 0; i < ctx->nb_cover_arts; i++) {
            /* NULL only if av_dict_set() failed to allocate it */
            const char *title = dict_get(ctx->cover_arts[i].meta, "title");
            if (title && !strcmp(title, "Front"))
                break;
        }
        art = &ctx->cover_arts[i == ctx->nb_cover_arts ? 0 : i];
    }

    /* Only a picture this output holds (crip_fmt_holds_picture()). Handed
     * any other, the FLAC muxer fails its header on a GIF and otherwise
     * writes the file without the picture, the MP3 muxer fails a write, and
     * the MP4 muxer fails its header. A user's own such cover is refused
     * before the rip, and the track block says the file holds none. */
    if (art->pkt && art->params && crip_fmt_holds_picture(cfmt, art->params->codec_id) &&
        !ctx->settings.disable_coverart_embedding) {
        s->st_img = avformat_new_stream(s->avf, NULL);
        if (!s->st_img) {
            cyanrip_log(ctx, 0, "Unable to alloc stream!\n");
            ret = AVERROR(ENOMEM);
            return ret;
        }
        /* A copy this stream owns, freed with the muxer's context; the art
         * keeps its own for every other output */
        ret = avcodec_parameters_copy(s->st_img->codecpar, art->params);
        if (ret < 0) {
            cyanrip_log(ctx, 0, "Unable to copy cover art parameters: %s!\n", av_err2str(ret));
            return ret;
        }
        s->st_img->disposition |= AV_DISPOSITION_ATTACHED_PIC;
        s->st_img->time_base = (AVRational){ 1, 25 };
        av_dict_copy(&s->st_img->metadata, art->meta, 0);

        /* Muxers derive the attached picture type from this tag, without
         * it the picture is typed "Other" and not thumbnailed by players */
        const char *title = dict_get(art->meta, "title");
        av_dict_set(&s->st_img->metadata, "comment",
                    title && !strcmp(title, "Back") ? "Cover (back)" :
                                                      "Cover (front)", 0);

        /* Checked: with the stream made and no packet, the muxer would wait
         * for a picture that never comes. Named as open_output() names a
         * clone of this packet that fails. */
        if (!s->cover_art_pkt)
            s->cover_art_pkt = av_packet_clone(art->pkt);
        if (!s->cover_art_pkt) {
            ret = AVERROR(ENOMEM);
            cyanrip_log(ctx, 0, "Error writing picture packet: %s!\n", av_err2str(ret));
            return ret;
        }
    }

    return 0;
}

/* Close a file being written: 0, or what a write to it came to */
static int crip_close_file(cyanrip_enc_ctx *s)
{
    int ret = avio_closep(&s->avf->pb);
    avformat_free_context(s->avf);
    s->avf = NULL;
    s->st_aud = s->st_img = NULL;
    return FFMIN(ret, 0);
}

/* Wait until more than `done` writes have been asked for: 1, or 0 when no
 * more will be. The tags to write are in `tags`, and `final` says whether
 * they are the final ones. */
static int crip_next_write(cyanrip_enc_ctx *s, int done, AVDictionary **tags, int *final)
{
    av_dict_free(tags);
    pthread_mutex_lock(&s->lock);
    while (s->writes_asked <= done && !s->no_more_writes)
        pthread_cond_wait(&s->cond, &s->lock);
    const int asked = s->writes_asked > done;
    av_dict_copy(tags, s->tags, 0);
    *final = s->tags_final;
    pthread_mutex_unlock(&s->lock);
    return asked;
}

static void crip_first_write_over(cyanrip_enc_ctx *s)
{
    if (!s->separate_writeout)
        return;
    pthread_mutex_lock(&s->lock);
    s->first_over = 1;
    pthread_cond_broadcast(&s->cond);
    pthread_mutex_unlock(&s->lock);
}

/* A file whose first write failed: closed, named, and where the disk was full
 * emptied. What was written of it is no track, and the room it takes is what
 * the log needs to say so: until 2026-12-29 the log of such a rip was cut off
 * there and unsigned, on a disk that held 2 MB of half a WAV. */
static void crip_not_whole(cyanrip_enc_ctx *s, int err)
{
    int emptied = 0;

    if (s->avf)
        crip_close_file(s);
    if ((err == AVERROR(ENOSPC) || err == AVERROR(EDQUOT)) && cyanrip_file_exists(s->path)) {
        AVIOContext *pb = NULL;
        char *ffpath = cr_ffmpeg_file_path(s->path);
        emptied = avio_open(&pb, ffpath, AVIO_FLAG_WRITE) >= 0 && avio_closep(&pb) >= 0;
        av_free(ffpath);
    }
    cyanrip_log(s->ctx, 0, "Not written whole: %s%s\n", s->path,
                emptied ? " (emptied, to leave room for the log)" : "");
}

/* Write the packets to the open muxer, and keep each for the next write if
 * there may be one */
static int crip_write_packets(cyanrip_enc_ctx *s, const AVDictionary *tags, int keep)
{
    AVPacket *pkt;
    int ret = open_output(s->ctx, s, tags);
    if (ret < 0) {
        cyanrip_log(s->ctx, 0, "Error writing to file: %s!\n", av_err2str(ret));
        return ret;
    }

    while (!atomic_load(&s->quit) && (pkt = cr_packet_fifo_pop(s->packet_fifo))) {
        if (keep && (ret = cr_packet_fifo_push(s->packets_kept, pkt)) < 0) {
            cyanrip_log(s->ctx, 0, "Error pushing packet to FIFO: %s!\n", av_err2str(ret));
            av_packet_free(&pkt);
            return ret;
        }

        /* Send frames to lavf */
        ret = av_interleaved_write_frame(s->avf, pkt);
        av_packet_free(&pkt);
        if (ret < 0) {
            cyanrip_log(s->ctx, 0, "Error writing packet: %s!\n", av_err2str(ret));
            return ret;
        }
    }
    if (keep && (ret = cr_packet_fifo_push(s->packets_kept, NULL)) < 0)
        cyanrip_log(s->ctx, 0, "Error pushing packet to FIFO: %s!\n", av_err2str(ret));

    return ret;
}

static int crip_write_trailer(cyanrip_enc_ctx *s)
{
    int ret = av_write_trailer(s->avf);
    if (ret < 0)
        cyanrip_log(s->ctx, 0, "Error writing trailer: %s!\n", av_err2str(ret));
    return FFMIN(ret, 0);
}

/* One file at a time is written again, so what the last step needs of the
 * disk beside the album is one more track */
static pthread_mutex_t crip_final_lock = PTHREAD_MUTEX_INITIALIZER;

/* What a rip killed in its last step left of this track, removed: a file of
 * crip_new_beside()'s naming for the track and format, last written ten
 * minutes before `part` was made. Both times are the folder's own, so another
 * computer's clock does not matter, and a rip still writing one writes to it
 * all the time. One removed in error costs that rip its final tags, which it
 * reports, and no audio. Not on Windows, where such a file is left.
 *
 * NOT BY avio_open_dir(). FFmpeg's avio_close_dir() closes descriptor 0 as
 * well (docs/KNOWN-ISSUES.md), which is the caller's stdin, and after that
 * the next file anything here opens. The first build that listed a folder so
 * closed it twice for each file: where another thread then held the number,
 * it and the file being written closed each other, and a good rip ended
 * `1 final tag write failed`. No build with it was published. */
#define CRIP_LEFT_SECONDS 600
static void crip_remove_left(const char *part)
{
#ifndef _WIN32
    const char *slash = strrchr(part, '/');
    const char *name = slash ? slash + 1 : part;
    const size_t head = sizeof("cyanrip-track00-") - 1;
    char *folder = slash ? av_strndup(part, slash + 1 - part) : av_strdup("./");
    DIR *dir = folder ? opendir(folder) : NULL;
    const struct dirent *e;
    struct stat own, st;

    if (dir && !fstatat(dirfd(dir), name, &own, 0))
        while ((e = readdir(dir)))
            if (strcmp(e->d_name, name) && strlen(e->d_name) == strlen(name) &&
                !strncmp(e->d_name, name, head) &&
                strspn(e->d_name + head, "0123456789abcdef") == 8 &&
                !strcmp(e->d_name + head + 8, name + head + 8) &&
                !fstatat(dirfd(dir), e->d_name, &st, AT_SYMLINK_NOFOLLOW) &&
                S_ISREG(st.st_mode) && st.st_mtime < own.st_mtime - CRIP_LEFT_SECONDS)
                unlinkat(dirfd(dir), e->d_name, 0);
    if (dir)
        closedir(dir);
    av_free(folder);
#endif
}

/* An empty file beside the track's, for the last step to write: its name in
 * *part, or an error and none.
 *
 * A NAME NO OTHER cyanrip CAN HAVE. Two rips can share a folder, an album's
 * two discs on two drives by the default naming alone, and until 2026-12-28
 * this name was the track's number and nothing else: each rip removed the
 * other's file, wrote its own under the same name, and renamed whichever was
 * there onto its own track, so one disc's audio could end up under the other's
 * name in a rip that ended `Ripping errors: 0`. Only a build that was never
 * published had it. Eight digits at random, and the file is made by an open
 * that fails where the name is taken, so chance costs another try. */
static int crip_new_beside(cyanrip_enc_ctx *s, char **part)
{
    const char *slash = strrchr(s->path, '/');

    for (int tries = 0; tries < 100; tries++) {
        *part = av_asprintf("%.*scyanrip-track%02i-%08" PRIx32 ".%s.part",
                            slash ? (int)(slash + 1 - s->path) : 0, s->path,
                            s->t->number, av_get_random_seed(), s->cfmt->ext);
        if (!*part)
            return AVERROR(ENOMEM);
        if (!cyanrip_make_like(*part, s->path)) {
            crip_remove_left(*part);
            return 0;
        }
        const int err = errno;
        av_freep(part);
        if (err != EEXIST)
            return AVERROR(err);
    }
    return AVERROR(EEXIST);
}

/* What the file at `path` is known by: 0, or an error and `size` -1. Only an
 * ordinary file is opened, since a pipe's open waits for its other end. */
static int crip_know_file(const char *path, crip_known *known)
{
    cyanrip_stat_t st;
    AVIOContext *pb = NULL;
    struct AVMD5 *md5 = av_md5_alloc();
    const int size = 1 << 18;
    uint8_t *buf = av_malloc(size);
    char *ffpath = NULL;
    int ret = 0;

    known->size = -1;
    if (!md5 || !buf) {
        ret = AVERROR(ENOMEM);
        goto end;
    }
    if (cyanrip_stat(path, &st)) {
        ret = AVERROR(errno);
        goto end;
    }
    if (!S_ISREG(st.st_mode)) {
        ret = AVERROR(ESPIPE);
        goto end;
    }
    ffpath = cr_ffmpeg_file_path(path);
    if ((ret = avio_open(&pb, ffpath, AVIO_FLAG_READ)) < 0)
        goto end;

    av_md5_init(md5);
    while ((ret = avio_read(pb, buf, size)) > 0)
        av_md5_update(md5, buf, ret);
    if (ret < 0 && ret != AVERROR_EOF)
        goto end;
    av_md5_final(md5, known->sum);
    known->size = st.st_size;
    ret = 0;

end:
    avio_closep(&pb);
    av_free(ffpath);
    av_free(buf);
    av_free(md5);
    return ret;
}

/* Why a track's file is not the one this rip wrote, or NULL where it is, or
 * where nothing says that it is not: one that could not be read then, or
 * cannot be now, is taken for ours, as every file was before `.42`. One that
 * is not there is not ours to make again, known or not: a folder renamed while
 * its last track was read has that track, written through its open file. */
static const char *crip_no_longer_ours(const cyanrip_enc_ctx *s)
{
    crip_known now;

    const int ret = crip_know_file(s->path, &now);
    if (ret == AVERROR(ENOENT) || ret == AVERROR(ENOTDIR))
        return "no longer there";
    if (s->known.size < 0)
        return NULL;
    if (ret == AVERROR(ESPIPE) ||
        (ret >= 0 && (now.size != s->known.size ||
                      memcmp(now.sum, s->known.sum, sizeof(now.sum)))))
        return "changed since it was written";
    return NULL;
}

/* Write a finished track's file again, with the tags known only now.
 *
 * ONLY WHERE THE FILE IS STILL THE ONE THIS RIP WROTE. It has been on the
 * disk for as long as the rest of the disc took, and in that time its owner,
 * or a program that watches the folder, may have renamed the album's folder,
 * moved the file, or added a tag to it. Written all the same, a renamed folder was
 * an encoder's failure over a whole file, a moved file came back beside itself,
 * and what had been changed was lost (`.42`'s second reader, 2026-12-28; no
 * build with it was published). Such a file is left alone, and said to be: it
 * is not an error of the rip's, and `Final tags:` does not count it. Asked
 * again at the end of the write, which for a long WAV takes seconds.
 *
 * NOTHING A KILL CAN DO HERE LOSES THE TRACK (US-102; Platterpus's round 48
 * lap 8 S12): the new file is written whole beside the old one and then takes
 * its name in one step, so at every moment that name is a whole file, with
 * the final tags or without them. Its own name is short and fixed, because
 * the track's may already be as long as a name can be.
 *
 * A name a rename would not only replace, a symbolic link, one of several
 * hard links or a device, is written over in place, as every file was before
 * `.42`; a kill then can cost that track, and a failure before the file is
 * opened, which is what empties it, cannot. So is one in a folder that takes no
 * new file, or whose owner a new one could not be given, which
 * --overwrite-existing meets: the file there is ours to write and not to
 * replace. */
static void crip_write_final(cyanrip_enc_ctx *s, const AVDictionary *tags)
{
    int ret = 0, opened = 0, swap = 1;
    char *part = NULL;

    pthread_mutex_lock(&crip_final_lock);

    const char *not_ours = crip_no_longer_ours(s);
    if (not_ours)
        goto end;

    swap = cyanrip_lone_file(s->path);
    if (swap && (ret = crip_new_beside(s, &part)) < 0) {
        if (ret != AVERROR(EACCES) && ret != AVERROR(EPERM))
            goto end;
        swap = 0;
    }

    const char *path = swap ? part : s->path;
    if ((ret = crip_open_muxer(s->ctx, s, path)) < 0 ||
        (ret = avcodec_parameters_copy(s->st_aud->codecpar, s->audio_par)) < 0)
        goto end;
    s->st_aud->time_base = (AVRational){ 1, s->audio_par->sample_rate };

    if ((ret = avio_open(&s->avf->pb, s->avf->url, AVIO_FLAG_WRITE)) < 0)
        goto end;
    opened = 1;
    if ((ret = crip_write_packets(s, tags, 0)) < 0 ||
        (ret = crip_write_trailer(s)) < 0 ||
        (ret = crip_close_file(s)) < 0)
        goto end;

    /* Told to stop, it holds what was written until then: not the file */
    if (atomic_load(&s->quit))
        ret = AVERROR_EXIT;
    else if (cyanrip_sync(path))
        ret = AVERROR(errno);
    else if (swap && !(not_ours = crip_no_longer_ours(s)) &&
             (cyanrip_finish_like(part, s->path) || cyanrip_replace(part, s->path)))
        ret = AVERROR(errno);

end:
    if (s->avf)
        crip_close_file(s);
    /* What failed may be that the file or its folder went meanwhile */
    if (ret < 0 && !not_ours && (swap || !opened))
        not_ours = crip_no_longer_ours(s);
    if (part && (ret < 0 || not_ours))
        cyanrip_remove(part);
    if (not_ours) {
        cyanrip_log(s->ctx, 0, "Not written again with its final tags: %s (%s)\n",
                    s->path, not_ours);
    } else if (ret < 0 && (swap || !opened)) {
        /* The rip has an error to report, and no file that is not whole */
        s->final_failed = 1;
        cyanrip_log(s->ctx, 0, "Unable to write %s again with its final tags: "
                    "%s; it is whole without them\n", s->path, av_err2str(ret));
    } else if (ret < 0) {
        cyanrip_log(s->ctx, 0, "Unable to write %s again with its final tags: "
                    "%s; it may not be whole\n", s->path, av_err2str(ret));
        atomic_store(&s->status, ret);
    } else {
        s->file_final = 1;
    }
    av_free(part);
    pthread_mutex_unlock(&crip_final_lock);
}

static void *cyanrip_track_encoding(void *ctx)
{
    cyanrip_enc_ctx *s = ctx;
    AVDictionary *tags = NULL;
    int ret = 0, flushing = 0;

    /* Under -K as well: an `Error writing packet:` of a full disk's went to
     * the log of the same disk, before the file gave it room (US-112) */
    cyanrip_log_hold_thread(&s->said);

    /* Allocate output packet */
    AVPacket *out_pkt = av_packet_alloc();
    if (!out_pkt) {
        ret = AVERROR(ENOMEM);
        cyanrip_log(s->ctx, 0, "Error while encoding: %s!\n", av_err2str(ret));
        goto fail;
    }

    while (!atomic_load(&s->quit)) {
        AVFrame *out_frame = NULL;

        if (!flushing) {
            out_frame = cr_frame_fifo_pop(s->fifo);
            flushing = !out_frame;
        }

        ret = audio_process_frame(ctx, &out_frame, flushing);
        if (ret == AVERROR(EAGAIN))
            continue;
        else if (ret)
            goto fail;

        /* Give frame */
        ret = avcodec_send_frame(s->out_avctx, out_frame);
        av_frame_free(&out_frame);
        if (ret < 0) {
            cyanrip_log(s->ctx, 0, "Error encoding: %s!\n", av_err2str(ret));
            goto fail;
        }

        /* Return loop */
        while (!atomic_load(&s->quit)) {
            ret = avcodec_receive_packet(s->out_avctx, out_pkt);
            if (ret == AVERROR_EOF) {
                ret = 0;
                goto write_trailer;
            } else if (ret == AVERROR(EAGAIN)) {
                ret = 0;
                break;
            } else if (ret < 0) {
                cyanrip_log(s->ctx, 0, "Error while encoding: %s!\n", av_err2str(ret));
                goto fail;
            }

            int sid = s->audio_stream_index;
            out_pkt->stream_index = sid;

            AVRational src_tb = s->out_avctx->time_base;
            AVRational dst_tb = s->avf->streams[sid]->time_base;

            /* Rescale timestamps to container */
            av_packet_rescale_ts(out_pkt, src_tb, dst_tb);

            if (s->separate_writeout) {
                /* Put encoded frame in FIFO */
                ret = cr_packet_fifo_push(s->packet_fifo, out_pkt);
                if (ret < 0) {
                    cyanrip_log(s->ctx, 0, "Error pushing packet to FIFO: %s!\n", av_err2str(ret));
                    goto fail;
                }
            } else {
                /* Send frame to lavf */
                ret = av_interleaved_write_frame(s->avf, out_pkt);
                if (ret < 0) {
                    cyanrip_log(s->ctx, 0, "Error writing packet: %s!\n", av_err2str(ret));
                    goto fail;
                }
             }

            /* Reset the packet */
            av_packet_unref(out_pkt);
        }
    }

write_trailer:
    av_packet_free(&out_pkt);

    if (!s->separate_writeout) {
        ret = crip_write_trailer(s);
        goto fail;
    }

    ret = cr_packet_fifo_push(s->packet_fifo, NULL);
    if (ret < 0) {
        cyanrip_log(s->ctx, 0, "Error pushing packet to FIFO: %s!\n", av_err2str(ret));
        goto fail;
    }

    /* The file, as soon as its track is ripped: a finished track is on the
     * disk while the next is read, whatever ends this process (US-102). One
     * whose read stopped is written when the rip ends, with what was read.
     * A format that cannot hold what is known only then is written once. */
    int final;
    const int again = crip_next_write(s, 0, &tags, &final) && !final && s->cfmt->any_tag;
    if (atomic_load(&s->quit))
        goto fail;
    if ((ret = crip_write_packets(s, tags, again)) < 0 ||
        (ret = crip_write_trailer(s)) < 0)
        goto fail;
    ret = crip_close_file(s);
    if (ret >= 0 && cyanrip_sync(s->path))
        ret = AVERROR(errno);
    if (ret < 0) {
        cyanrip_log(s->ctx, 0, "Error writing to file: %s!\n", av_err2str(ret));
        goto fail;
    }
    s->file_written = 1;
    s->file_final = final;
    if (again)
        crip_know_file(s->path, &s->known);
    crip_first_write_over(s);

    if (!again || !crip_next_write(s, 1, &tags, &final) || atomic_load(&s->quit))
        goto fail;
    FFSWAP(AVBufferRef *, s->packet_fifo, s->packets_kept);
    crip_write_final(s, tags);

fail:
    av_packet_free(&out_pkt);
    av_dict_free(&tags);

    /* The file first: once `status` says so the rip logs it, on what may be
     * the same full disk */
    if (ret < 0) {
        if (!s->file_written)
            crip_not_whole(s, ret);
        atomic_store(&s->status, ret);
    }
    crip_first_write_over(s);

    return NULL;
}

/* Ask for a track's file, with the tags the track has now, or for it again
 * with the final ones. The encoder thread writes it and this does not wait. */
void cyanrip_writeout_track(cyanrip_ctx *ctx, cyanrip_enc_ctx *s, int final)
{
    if (!s || !s->separate_writeout)
        return;

    pthread_mutex_lock(&s->lock);
    av_dict_free(&s->tags);
    av_dict_copy(&s->tags, s->t->meta, 0);
    s->tags_final = final;
    s->writes_asked++;
    pthread_cond_broadcast(&s->cond);
    pthread_mutex_unlock(&s->lock);
}

/* Wait until a file asked for has been written, or has failed, and log what
 * its encoder said. Its thread says nothing more until the next is asked for. */
void cyanrip_wait_written(cyanrip_enc_ctx *s)
{
    if (!s || !s->separate_writeout)
        return;

    pthread_mutex_lock(&s->lock);
    while (s->writes_asked && !s->first_over)
        pthread_cond_wait(&s->cond, &s->lock);
    const int asked = s->writes_asked;
    pthread_mutex_unlock(&s->lock);

    if (asked) {
        cyanrip_log_held(s->ctx, &s->said);
        av_bprint_clear(&s->said);
    }
}

/* Whether a track's file is not to be opened, which stops the rip: a file is
 * there already, or this run has written it for another track, whose name the
 * same ISRC or the lack of one gave it, or a name that the file system takes
 * for this one (US-114). Said before it returns. */
int crip_refuse_at_open(cyanrip_ctx *ctx, const char *path)
{
    int ours = 0, one_name = 0;
    for (const AVDictionaryEntry *e = NULL; !one_name && (e = av_dict_get(ctx->files_written, "", e, AV_DICT_IGNORE_SUFFIX));) {
        one_name = !strcmp(e->key, path);
        ours |= one_name || cyanrip_same_file(e->key, path);
    }

    /* The number is in a scheme as {track}, or as |track| inside an {if} */
    if (ours && !one_name && (strstr(ctx->settings.track_name_scheme, "{track}") ||
                              strstr(ctx->settings.track_name_scheme, "|track|")))
        cyanrip_log(ctx, 0, "%s is the file of a track ripped before this one, by a link; "
                    "the rip stops at this track. Remove the link, or choose another "
                    "folder with -D.\n", path);
    else if (ours)
        cyanrip_log(ctx, 0, "%s is the file of a track ripped before this one; "
                    "the rip stops at this track. Put {track} in the naming scheme "
                    "with -F, so that each has a name of its own.\n", path);
    else if (cyanrip_would_overwrite(ctx->settings.overwrite_existing,
                                     ctx->files_written, path))
        cyanrip_log(ctx, 0, "%s already exists and this rip would overwrite it; "
                    "the rip stops at this track. Pass --overwrite-existing "
                    "to replace it, or choose another folder with -D.\n", path);
    else
        return 0;
    ctx->overwrite_refused = 1;
    return 1;
}

int cyanrip_init_track_encoding(cyanrip_ctx *ctx, cyanrip_enc_ctx **enc_ctx,
                                cyanrip_track *t, enum cyanrip_output_formats format)
{
    int ret = 0;
    const cyanrip_out_fmt *cfmt = &crip_fmt_info[format];
    cyanrip_enc_ctx *s = av_mallocz(sizeof(*s));
    int deemphasis = crip_deemphasis_active(ctx, t);

    const AVCodec *out_codec = NULL;

    av_bprint_init(&s->said, 0, AV_BPRINT_SIZE_UNLIMITED);
    s->t = t;
    s->ctx = ctx;
    s->cfmt = cfmt;
    s->separate_writeout = ctx->separate_writeout;
    s->known.size = -1;
    atomic_init(&s->status, 0);
    atomic_init(&s->quit, 0);

    s->path = crip_get_path(ctx, CRIP_PATH_TRACK, 1, cfmt, t);
    ret = crip_open_muxer(ctx, s, s->path);
    if (ret < 0)
        goto fail;

    /* Find encoder */
    out_codec = crip_out_codec(cfmt, ctx->settings.decode_hdcd);

    if (!out_codec) {
        cyanrip_log(ctx, 0, "Codec not found (not compiled in lavc?)!\n");
        ret = AVERROR(ENOMEM);
        goto fail;
    }

    /* Output avctx */
    s->out_avctx = setup_out_avctx(ctx, s->avf, out_codec, cfmt, ctx->settings.bitrate,
                                   ctx->settings.decode_hdcd, deemphasis);
    if (!s->out_avctx) {
        cyanrip_log(ctx, 0, "Unable to init output avctx!\n");
        ret = AVERROR(ENOMEM);
        goto fail;
    }

    /* Set primary audio stream's parameters */
    s->st_aud->time_base = (AVRational){ 1, s->out_avctx->sample_rate };
    s->audio_stream_index = s->st_aud->index;

    /* Open encoder, with --encoder-option's keys, which were each tried on
     * this encoder before anything was read (crip_check_encoder_options()) */
    AVDictionary *enc_opts = NULL;
    av_dict_copy(&enc_opts, ctx->settings.encoder_opts, 0);
    ret = avcodec_open2(s->out_avctx, out_codec, &enc_opts);
    av_dict_free(&enc_opts);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Could not open output codec context!\n");
        goto fail;
    }

    /* Set codecpar */
    ret = avcodec_parameters_from_context(s->st_aud->codecpar, s->out_avctx);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Couldn't copy codec params!\n");
        goto fail;
    }

    s->audio_par = avcodec_parameters_alloc();
    if (!s->audio_par) {
        ret = AVERROR(ENOMEM);
        goto fail;
    }
    ret = avcodec_parameters_copy(s->audio_par, s->st_aud->codecpar);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Couldn't copy codec params!\n");
        goto fail;
    }

    /* Open for writing; S33's third stage (cyanrip_main.c, at
     * crip_refuse_existing()): a name that took what this track's read set */
    if (crip_refuse_at_open(ctx, s->path)) {
        ret = AVERROR(EEXIST);
        goto fail;
    }
    cyanrip_note_written(&ctx->files_written, s->path);
    ret = avio_open(&s->avf->pb, s->avf->url, AVIO_FLAG_WRITE);
    if (ret < 0) {
        cyanrip_log(ctx, 0, "Couldn't open %s: %s! Invalid folder name? Try -D <folder>.\n", s->path, av_err2str(ret));
        goto fail;
    }

    /* SWR */
    s->swr = setup_init_swr(ctx, s->out_avctx,
                            ctx->settings.decode_hdcd, deemphasis);
    if (!s->swr) {
        ret = AVERROR(ENOMEM);
        goto fail;
    }

    /* FIFO */
    s->fifo = cr_frame_fifo_create(-1, FRAME_FIFO_BLOCK_NO_INPUT);
    if (!s->fifo) {
        ret = AVERROR(ENOMEM);
        goto fail;
    }

    if (s->separate_writeout) {
        /* The packets, and the asking for a write */
        ret = pthread_mutex_init(&s->lock, NULL);
        if (ret == 0 && (ret = pthread_cond_init(&s->cond, NULL)) != 0)
            pthread_mutex_destroy(&s->lock);
        if (ret != 0) {
            ret = AVERROR(ret);
            goto fail;
        }
        s->lock_ready = 1;

        s->packet_fifo = cr_packet_fifo_create(-1, 0);
        s->packets_kept = cr_packet_fifo_create(-1, 0);
        if (!s->packet_fifo || !s->packets_kept) {
            ret = AVERROR(ENOMEM);
            goto fail;
        }
    } else {
        ret = open_output(ctx, s, t->meta);
        if (ret < 0)
            goto fail;
    }

    ret = pthread_create(&s->thread, NULL, cyanrip_track_encoding, s);
    if (ret != 0) {
        ret = AVERROR(ret);
        goto fail;
    }
    s->thread_started = 1;

    *enc_ctx = s;

    return 0;

fail:
    cyanrip_end_track_encoding(&s);

    return ret;
}
